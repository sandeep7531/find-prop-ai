# proxy_manager.py
import requests
import random
import time
from bs4 import BeautifulSoup
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FreeProxyManager:
    def __init__(self):
        self.proxies = []
        self.last_refresh = 0
        self.refresh_interval = 300  # Refresh every 5 minutes
        self.refresh_proxies()

    def refresh_proxies(self):
        """Fetch fresh proxies from multiple free sources"""
        current_time = time.time()
        if current_time - self.last_refresh < self.refresh_interval:
            return

        self.proxies = []
        self.fetch_from_free_proxy_list()
        self.fetch_from_geonode()
        
        logger.info(f"Refreshed proxy list. Total proxies: {len(self.proxies)}")
        self.last_refresh = current_time

    def fetch_from_free_proxy_list(self):
        """Fetch proxies from free-proxy-list.net"""
        try:
            url = 'https://free-proxy-list.net/'
            response = requests.get(url, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            for row in soup.select('table tbody tr'):
                cols = row.find_all('td')
                if len(cols) >= 7:
                    ip = cols[0].text.strip()
                    port = cols[1].text.strip()
                    https = cols[6].text.strip()
                    
                    if https == 'yes':
                        proxy = f"http://{ip}:{port}"
                        if self.test_proxy(proxy):
                            self.proxies.append({"server": proxy})
                            
        except Exception as e:
            logger.error(f"Error fetching from free-proxy-list: {e}")

    def fetch_from_geonode(self):
        """Fetch proxies from geonode"""
        try:
            url = 'https://proxylist.geonode.com/api/proxy-list?limit=100&page=1&sort_by=lastChecked&sort_type=desc&protocols=http%2Chttps'
            response = requests.get(url, timeout=10)
            data = response.json()
            
            for proxy in data.get('data', []):
                proxy_url = f"http://{proxy['ip']}:{proxy['port']}"
                if self.test_proxy(proxy_url):
                    self.proxies.append({"server": proxy_url})
                    
        except Exception as e:
            logger.error(f"Error fetching from geonode: {e}")

    def test_proxy(self, proxy_url, timeout=5):
        """Test if proxy is working"""
        try:
            test_url = 'http://www.google.com'
            proxies = {
                'http': proxy_url,
                'https': proxy_url
            }
            response = requests.get(test_url, proxies=proxies, timeout=timeout)
            return response.status_code == 200
        except:
            return False

    def get_next_proxy(self):
        """Get next working proxy"""
        if not self.proxies:
            self.refresh_proxies()
        
        if not self.proxies:
            return None
            
        return random.choice(self.proxies)

# Usage example
proxy_manager = FreeProxyManager()