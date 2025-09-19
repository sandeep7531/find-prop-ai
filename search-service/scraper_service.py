# scraper_service.py

from fastapi import FastAPI, Query, HTTPException
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import random
import time
import logging
import asyncio
from typing import List, Dict, Optional, Any
from urllib.parse import urlparse, urljoin
import re
import json 
from datetime import datetime

# Configure logging
logging.basicConfig( 
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI()

class WebsiteParser:
    """Generic parser that can be configured for any website."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_url = config.get('base_url', '')
        self.selectors = config.get('selectors', {})

    def parse_listing(self, html_content: str) -> List[Dict]:
        """Parse listings from any website based on configuration."""
        results = []
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Find all listing containers
            listings = soup.select(self.selectors.get('listing_container', 'div'))
            
            for listing in listings:
                try:
                    extracted_data = self.extract_listing_data(listing)
                    if self.is_valid_listing(extracted_data):
                        results.append(extracted_data)
                except Exception as e:
                    logger.error(f"Error parsing individual listing: {str(e)}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error parsing HTML content: {str(e)}")
            
        return results

    def extract_listing_data(self, listing: BeautifulSoup) -> Dict:
        """Extract data from a listing using flexible selectors."""
        data = {}
        
        # Extract basic information using configured selectors
        for field, selector in self.selectors.items():
            if isinstance(selector, str):
                element = listing.select_one(selector)
                if element:
                    data[field] = self.clean_text(element.text)
            elif isinstance(selector, dict):
                # Handle nested selectors (e.g., for images)
                data[field] = self.extract_nested_data(listing, selector)

        # Extract and structure the price
        if 'price_raw' in data:
            data['price'] = self.extract_price(data['price_raw'])
            
        # Extract images
        data['images'] = self.extract_images(listing)
        
        # Add metadata
        data['source'] = self.config.get('name', 'Unknown')
        data['scraped_at'] = datetime.now().isoformat()
        
        return data

    def extract_nested_data(self, listing: BeautifulSoup, selector_config: Dict) -> Any:
        """Handle nested data structures like images or amenities."""
        if 'type' not in selector_config:
            return None
            
        if selector_config['type'] == 'images':
            return self.extract_images(listing, selector_config.get('selectors', {}))
        elif selector_config['type'] == 'amenities':
            return self.extract_amenities(listing, selector_config.get('selector'))
        elif selector_config['type'] == 'attributes':
            return self.extract_attributes(listing, selector_config.get('selectors', {}))
            
        return None

    def extract_images(self, listing: BeautifulSoup, selectors: Dict = None) -> List[str]:
        """Extract all image URLs from various possible locations."""
        images = []
        
        # Default image attributes to check
        img_attrs = ['src', 'data-src', 'data-lazy', 'data-original']
        
        # Use provided selectors or default to img tags
        selectors = selectors or {'img': 'img'}
        
        for selector in selectors.values():
            elements = listing.select(selector)
            for element in elements:
                # Check for image in attributes
                for attr in img_attrs:
                    if element.has_attr(attr):
                        url = element[attr]
                        if self.is_valid_image_url(url):
                            images.append(self.normalize_url(url))
                
                # Check for background-image style
                style = element.get('style', '')
                if 'background-image' in style:
                    url = re.search(r'urlKATEX_INLINE_OPEN[\'"]?(.*?)[\'"]?KATEX_INLINE_CLOSE', style)
                    if url and self.is_valid_image_url(url.group(1)):
                        images.append(self.normalize_url(url.group(1)))

        return list(dict.fromkeys(images))  # Remove duplicates while preserving order

    def extract_price(self, price_text: str) -> Dict:
        """Extract structured price information from text."""
        try:
            # Remove currency symbols and clean text
            clean_text = re.sub(r'[^\d.,\s-]', '', price_text).strip()
            
            # Handle different price formats
            if '-' in clean_text:  # Price range
                min_price, max_price = map(self.parse_number, clean_text.split('-'))
                return {
                    "min": min_price,
                    "max": max_price,
                    "exact": None,
                    "raw": price_text
                }
            else:  # Single price
                price = self.parse_number(clean_text)
                return {
                    "min": None,
                    "max": None,
                    "exact": price,
                    "raw": price_text
                }
        except Exception as e:
            logger.error(f"Price extraction error: {str(e)}")
            return {"min": None, "max": None, "exact": None, "raw": price_text}

    def parse_number(self, text: str) -> Optional[int]:
        """Convert text number (including K, L, Cr) to integer."""
        try:
            text = text.strip().lower()
            number = float(''.join(filter(str.isdigit, text)))
            
            if 'cr' in text:
                number *= 10000000
            elif 'l' in text or 'lac' in text:
                number *= 100000
            elif 'k' in text:
                number *= 1000
                
            return int(number)
        except:
            return None

    def is_valid_image_url(self, url: str) -> bool:
        """Validate image URLs."""
        if not url:
            return False
            
        try:
            url = url.lower()
            return (
                url.startswith(('http://', 'https://', '/')) and
                any(ext in url for ext in ['.jpg', '.jpeg', '.png', '.webp'])
            )
        except:
            return False

    def normalize_url(self, url: str) -> str:
        """Ensure URLs are absolute."""
        if url.startswith('//'):
            return f'https:{url}'
        elif url.startswith('/'):
            return urljoin(self.base_url, url)
        return url

    def clean_text(self, text: str) -> str:
        """Clean extracted text."""
        if not text:
            return ''
        return ' '.join(text.split())

    def is_valid_listing(self, data: Dict) -> bool:
        """Validate extracted listing data."""
        required_fields = self.config.get('required_fields', ['title', 'price'])
        return all(data.get(field) for field in required_fields)

async def scrape_website(url: str, config: Dict) -> List[Dict]:
    """Scrape a website using Playwright."""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            )
            
            page = await context.new_page()
            
            # Configure page behavior
            await page.set_default_timeout(30000)
            await page.set_viewport_size({"width": 1920, "height": 1080})
            
            # Navigate to the page
            response = await page.goto(url)
            if not response.ok:
                logger.error(f"Failed to load {url}: {response.status}")
                return []
                
            # Wait for content to load
            await page.wait_for_load_state("domcontentloaded")
            
            # Get the page content
            content = await page.content()
            
            # Parse the content
            parser = WebsiteParser(config)
            results = parser.parse_listing(content)
            
            return results
            
    except Exception as e:
        logger.error(f"Error scraping {url}: {str(e)}")
        return []

@app.post("/scrape")
async def scrape_properties(
    urls: List[str],
    config: Dict = None,
    max_results: int = Query(default=10, description="Maximum number of results per site")
):
    """
    Scrape property listings from provided URLs using custom configuration.
    
    Example config:
    {
        "name": "Custom Site",
        "base_url": "https://example.com",
        "selectors": {
            "listing_container": ".property-card",
            "title": ".property-title",
            "price_raw": ".property-price",
            "location": ".property-location",
            "images": {
                "type": "images",
                "selectors": {
                    "main": ".main-image",
                    "gallery": ".gallery-image"
                }
            },
            "amenities": {
                "type": "attributes",
                "selector": ".amenities-list"
            }
        },
        "required_fields": ["title", "price"]
    }
    """
    
    try:
        all_results = []
        
        # Use default config if none provided
        config = config or {
            "name": "Generic",
            "selectors": {
                "listing_container": "div",
                "title": "h2,h3",
                "price_raw": "*[contains(text(),'₹')]",
                "images": {"type": "images", "selectors": {"img": "img"}}
            }
        }
        
        # Scrape each URL
        for url in urls:
            results = await scrape_website(url, config)
            all_results.extend(results[:max_results])
            
        return {
            "status": "success",
            "total_results": len(all_results),
            "results": all_results
        }
        
    except Exception as e:
        logger.error(f"API error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={"error": "Scraping failed", "message": str(e)}
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8002)
    