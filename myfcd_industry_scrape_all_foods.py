#!/usr/bin/env python3
"""
Production MyFCD Scraper (Industry)- Scrapes ALL food items from the database

This script is the main entry point for scraping the entire MyFCD (Malaysian Food 
Composition Database) Industrywebsite. It uses Selenium WebDriver to automate browser 
interactions and extract nutritional data for all available industry food items.

The scraper will:
1. Navigate to the MyFCD Industry website
2. Find and click through all food items
3. Extract detailed nutritional information for each food
4. Save the data as individual JSON files in the datasets_myfcd_industry/ directory
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from myfcd_industry_scraper import ProductionSeleniumScraper


def main():
    """Main function to scrape ALL food data"""
    print("=== Production MyFCD Industry Food Composition Database Scraper ===")
    print(" Target: https://myfcd.moh.gov.my/myfcdindustri/")
    print(" Output: datasets_myfcd_industry/")
    print(" Expected: Industry food database items")
    print(" Estimated time: ~18-26 minutes")
    print("=" * 70)
    
    try:
        print(" Starting full scraping process...")
        print(" This will scrape ALL industry food items. Press Ctrl+Z/Ctrl+C to interrupt if needed.")
        print()
        
        scraper = ProductionSeleniumScraper()
        
        scraper.scrape_all_foods(max_items=None)
        
        print("\n" + "=" * 70)
        print(" Full scraping completed successfully!")
        print(" Check the output directory for all JSON files")
        
    except KeyboardInterrupt:
        print("\n  Scraping interrupted by user")
        print(" Partial results may be available in the output directory")
        return 1
    except Exception as e:
        print(f"\n Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
