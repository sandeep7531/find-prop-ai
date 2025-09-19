import express from "express";
import OpenAI from "openai";
import cors from "cors";
import dotenv from "dotenv";
import {
  PLANNER_AGENT_PROMPT,
  EXTRACTION_AGENT_PROMPT,
  PRESENTATION_AGENT_PROMPT,
} from "./prompts.js";

// Initialize environment and Express
dotenv.config();
const app = express();
const port = 3001;

app.use(cors({ origin: "http://localhost:5173" }));
app.use(express.json());

const openai = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });
const LLM_MODEL = "gpt-4o";

// Property website configurations
const PROPERTY_SITE_CONFIGS = {
  MAGIC_BRICKS: {
    name: "MagicBricks",
    base_url: "https://www.magicbricks.com",
    selectors: {
      listing_container: ".mb-srp__card",
      title: ".mb-srp__card--title",
      price_raw: ".mb-srp__card__price--amount",
      location: ".mb-srp__card__heading--info-locality",
      images: {
        type: "images",
        selectors: {
          main: "img.mb-srp__card__photo",
          gallery: ".mb-srp__card__gallery img",
        },
      },
      amenities: {
        type: "attributes",
        selector: ".mb-srp__card__summary__list",
      },
    },
  },
  // Add other property site configs here
};

// Agent Functions
async function runPlannerAgent(userQuery) {
  console.log("--- 1. Running Planner Agent ---");
  console.log(`[DEBUG] Planner Agent received input: "${userQuery}"`);

  const response = await openai.chat.completions.create({
    model: LLM_MODEL,
    response_format: { type: "json_object" },
    messages: [
      { role: "system", content: PLANNER_AGENT_PROMPT },
      { role: "user", content: userQuery },
    ],
  });

  const plan = JSON.parse(response.choices[0].message.content);
  console.log("✅ Planner Output (Plan):", plan);
  return plan;
}

async function runResearchAgent(plan) {
  console.log("--- 2. Running Research Agent ---");
  console.log(
    "[DEBUG] Research Agent received plan:",
    JSON.stringify(plan, null, 2)
  );

  const searchTargets = buildSearchTargets(plan);

  try {
    const results = await Promise.all([
      ...searchTargets.map((target) =>
        scrapeWebsite(target.url, target.config)
      ),
    ]);

    const allResults = results.flat().filter(Boolean);
    const uniqueResults = removeDuplicates(allResults);

    console.log(
      `✅ Research Agent found ${uniqueResults.length} unique results`
    );
    return uniqueResults;
  } catch (error) {
    console.error("❌ Research Agent error:", error);
    return [];
  }
}

async function runExtractionAgent(rawResults) {
  console.log("--- 3. Running Extraction Agent ---");
  console.log(`Processing ${rawResults.length} results...`);

  const extractionPromises = rawResults.map(async (result) => {
    const content = prepareContentForExtraction(result);

    try {
      const response = await openai.chat.completions.create({
        model: LLM_MODEL,
        response_format: { type: "json_object" },
        messages: [
          { role: "system", content: EXTRACTION_AGENT_PROMPT },
          { role: "user", content: content },
        ],
      });

      const extractedData = JSON.parse(response.choices[0].message.content);

      if (extractedData.is_listing) {
        return {
          ...extractedData,
          source_url: result.url || result.href,
          original_title: result.title,
          images: result.images || [result.image_url].filter(Boolean),
          source: result.source,
          raw_data: result,
        };
      }
    } catch (e) {
      console.error(`❌ Extraction failed for one item: ${e.message}`);
    }
    return null;
  });

  const extractedProperties = (await Promise.all(extractionPromises)).filter(
    (p) => p !== null
  );

  console.log(
    `✅ Extraction Agent created ${extractedProperties.length} valid properties`
  );
  return extractedProperties;
}

async function runPresentationAgent(properties) {
  console.log("--- 4. Running Presentation Agent ---");

  try {
    const response = await openai.chat.completions.create({
      model: LLM_MODEL,
      response_format: { type: "json_object" },
      messages: [
        { role: "system", content: PRESENTATION_AGENT_PROMPT },
        { role: "user", content: JSON.stringify(properties) },
      ],
    });

    return JSON.parse(response.choices[0].message.content);
  } catch (error) {
    console.error("❌ Presentation Agent error:", error);
    return {
      summary_text: "Failed to generate presentation",
      properties: properties,
    };
  }
}

// Helper Functions
function buildSearchTargets(plan) {
  const searchTargets = [];
  const { city, bedrooms, budget } = extractSearchParams(plan);

  Object.values(PROPERTY_SITE_CONFIGS).forEach((siteConfig) => {
    const url = buildSearchUrl(siteConfig.name, { city, bedrooms, budget });
    if (url) {
      searchTargets.push({
        url,
        config: {
          ...siteConfig,
          required_fields: ["title", "price_raw"],
        },
      });
    }
  });

  return searchTargets;
}

function buildSearchUrl(siteName, params) {
  const { city, bedrooms, budget } = params;
  const maxPrice = budget?.max || "";
  const bhk = bedrooms ? `${bedrooms}bhk` : "";

  // Add your URL building logic here for each site
  // Return null if the site is not supported
  return null;
}

async function scrapeWebsite(url, config) {
  if (!url) return [];

  try {
    const response = await fetch("http://localhost:8002/scrape", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        urls: [url],
        config: config,
        max_results: 10,
      }),
    });

    if (!response.ok)
      throw new Error(`Scraper responded with ${response.status}`);
    const data = await response.json();
    return data.results || [];
  } catch (error) {
    console.error(`❌ Scraping error for ${config.name}:`, error);
    return [];
  }
}

function extractSearchParams(plan) {
  return {
    city: plan.location?.city?.toLowerCase() || "delhi",
    bedrooms: plan.bedrooms || null,
    budget: plan.budget || null,
    propertyType: plan.property_type || "apartment",
    transactionType: plan.transaction_type || "rent",
  };
}

function prepareContentForExtraction(result) {
  return `
Property Details:
Title: ${result.title || ""}
Price: ${result.price?.raw || result.price_raw || ""}
Location: ${result.location || result.location_details || ""}
Description: ${result.description || result.body || ""}
Images: ${(result.images || [result.image_url]).filter(Boolean).join(", ")}
Amenities: ${(result.amenities || []).join(", ")}
Source: ${result.source || "Unknown"}
URL: ${result.url || result.href || ""}
  `.trim();
}

function removeDuplicates(results) {
  const seen = new Set();
  return results.filter((result) => {
    const key =
      result.url ||
      result.href ||
      `${result.title}-${result.price?.raw || ""}-${result.location || ""}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

// Main API Endpoint
app.post("/api/agent-search", async (req, res) => {
  const { query } = req.body;
  if (!query) {
    return res.status(400).json({ error: "Query is required" });
  }

  try {
    const plan = await runPlannerAgent(query);
    const rawResults = await runResearchAgent(plan);

    if (rawResults.length === 0) {
      return res.json({
        summary_text: "No properties found matching your criteria.",
        properties: [],
      });
    }

    const properties = await runExtractionAgent(rawResults);
    if (properties.length === 0) {
      return res.json({
        summary_text: "Found some listings but none matched your criteria.",
        properties: [],
      });
    }

    const finalResponse = await runPresentationAgent(properties);
    res.json(finalResponse);
  } catch (error) {
    console.error("❌ Workflow error:", error);
    res.status(500).json({ error: "The agent workflow failed." });
  }
});

// Start the server
app.listen(port, () => {
  console.log(`🚀 Server running at http://localhost:${port}`);
});
