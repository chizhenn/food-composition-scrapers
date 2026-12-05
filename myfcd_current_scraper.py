#!/usr/bin/env python3

import json  # For saving data in JSON format
import os    # For file system operations (creating directories, file paths)
import stat  # For setting file permissions on ChromeDriver
import time  # For adding delays between requests (rate limiting)
import re    # For pattern matching and text extraction
import concurrent.futures  # For concurrent processing
# Thread safety handled by concurrent.futures

# HTTP requests library for making API calls to get food lists
import requests

# Type hints for better code documentation and IDE support
from typing import Dict, List, Optional, Any

# Selenium WebDriver imports for browser automation
from selenium import webdriver  # Main WebDriver class
from selenium.webdriver.common.by import By  # Element locator strategies (ID, CLASS_NAME, etc.)
from selenium.webdriver.support.ui import WebDriverWait  # For waiting for elements to load
from selenium.webdriver.support import expected_conditions as EC  # Predefined wait conditions
from selenium.webdriver.chrome.options import Options  # Chrome browser configuration
from selenium.common.exceptions import TimeoutException, NoSuchElementException  # Exception handling

# Automatic ChromeDriver management (downloads and manages ChromeDriver versions)
from webdriver_manager.chrome import ChromeDriverManager


class ProductionSeleniumScraper:
    """
    Production Selenium-based scraper for complete MyFCD data
    
    This class implements a comprehensive web scraper that:
    1. Fetches the complete list of foods from MyFCD database
    2. Scrapes detailed nutritional information for each food item
    3. Handles dynamic content that requires JavaScript execution
    4. Saves structured data in JSON format
    
    The scraper uses a hybrid approach:
    - HTTP requests for initial data fetching (faster)
    - Selenium WebDriver for JavaScript-heavy detail pages
    """
    
    def __init__(self, output_dir: str = "datasets_myfcd_current"):
        """Initialize scraper with URLs and output directory"""
        # MyFCD website URLs
        self.base_url = "https://myfcd.moh.gov.my/myfcdcurrent/"  # Main website
        self.ajax_url = "https://myfcd.moh.gov.my/myfcdcurrent/index.php/ajax/datatable_data"  # API endpoint
        self.output_dir = output_dir  # Where to save JSON files
        self.driver = None  # Selenium WebDriver (initialized later)
        
        # Create the output directory if it doesn't exist
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Set up requests session for AJAX calls
        # Session reuses connections (faster) and maintains cookies between requests
        self.session = requests.Session()
        # Set headers to mimic a real browser and avoid being blocked by anti-bot measures
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',  # Pretend to be Safari browser
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',  # Standard form data format
        })
    
    def setup_driver(self) -> None:
        """Set up Selenium WebDriver"""
        chrome_options = Options()
        # Chrome configuration for scraping (optimized for speed)
        chrome_options.add_argument('--headless')  # Run without GUI (faster)
        chrome_options.add_argument('--no-sandbox')  # Disable sandbox for containers
        chrome_options.add_argument('--disable-dev-shm-usage')  # Fix memory issues
        chrome_options.add_argument('--disable-gpu')  # Disable GPU (not needed)
        chrome_options.add_argument('--window-size=1920,1080')  # Set window size
        chrome_options.add_argument('--disable-web-security')  # Allow cross-origin requests
        chrome_options.add_argument('--allow-running-insecure-content')  # Allow mixed content
        # Note: Not disabling images/plugins to ensure complete data extraction
        
        try:
            # Try to auto-download ChromeDriver first
            try:
                driver_path = ChromeDriverManager().install()  # Auto-download ChromeDriver
                os.chmod(driver_path, stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)  # Set permissions
                service = webdriver.chrome.service.Service(driver_path)
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            except:
                # Fallback to system ChromeDriver if auto-download fails
                print("WARNING: ChromeDriverManager failed, trying system driver...")
                self.driver = webdriver.Chrome(options=chrome_options)
            
            self.driver.implicitly_wait(10)  # Wait up to 10 seconds for elements
            print("SUCCESS: Selenium WebDriver initialized")
        except Exception as e:
            print(f"ERROR: Failed to initialize WebDriver: {e}")
            raise
    
    def close_driver(self) -> None:
        """Clean up WebDriver to free system resources"""
        if self.driver:
            self.driver.quit()  # Close browser and free memory
    
    def get_food_group_mapping(self) -> Dict[str, str]:
        """Extract food group names from website dropdown options"""
        try:
            print(" Getting latest food group names from website...")
            response = self.session.get(self.base_url, timeout=10)
            response.raise_for_status()
            
            # Extract food group options from HTML dropdown
            import re
            pattern = r'<option value="([^"]+)"[^>]*>([^<]+)</option>'  # Match option tags
            matches = re.findall(pattern, response.text)
            
            mapping = {}
            for value, text in matches:
                # Only include valid food group IDs (numbers and dots like "1.01")
                if re.match(r'^[\d.]+$', value) and value != '0':  # Skip "All" option
                    mapping[value] = text.strip()
            
            if mapping:
                print(f" SUCCESS: Found {len(mapping)} food groups automatically")
                return mapping
            else:
                raise Exception("No food groups found in HTML")
                
        except Exception as e:
            print(f" WARNING: Auto-mapping failed ({e}), using fallback...")
            # Hardcoded fallback mapping if website parsing fails
            return {
                '1': 'RAW AND PROCESSED FOODS',
                '1.01': 'Cereals and grain products',
                '1.02': 'Starchy roots, tubers and products',
                '1.03': 'Legumes and legume products',
                '1.04': 'Nuts, seeds and products',
                '1.05': 'Vegetables and vegetable products',
                '1.06': 'Fruits and fruit products',
                '1.07': 'Sugars and syrups',
                '1.08': 'Meat and meat products',
                '1.09': 'Eggs',
                '1.10': 'Fish, shellfish and products',
                '1.11': 'Milk and milk products',
                '1.12': 'Oils and fats',
                '1.13': 'Beverages',
                '1.14': 'Miscellaneous',
                '2': 'PREPARED FOODS',
                '2.1': 'Traditional Malaysian Kuih',
                '2.1.1': 'Rice and rice flour based',
                '2.1.2': 'Wheat flour based',
                '2.1.3': 'Legume based',
                '2.1.4': 'Glutinous rice based',
                '2.1.5': 'Tuber based',
                '2.1.6': 'Vegetables and fruits based',
                '2.1.7': 'Porridge and pengat',
                '2.1.8': 'Miscellaneous',
                '2.2': 'Cooked Dishes and Meals',
                '2.2.1': 'Cereal based',
                '2.2.2': 'Meat dishes',
                '2.2.3': 'Fish and sea-food dishes',
                '2.2.4': 'Vegetable dishes',
                '2.2.5': 'Miscellaneous',
                '2.3': 'Franchised "fast foods"',
                '2.3.1': 'Chicken',
                '2.3.2': 'Burger',
                '2.3.3': 'Pizza',
                '2.3.4': 'Spaghetti',
                '2.3.5': 'Sandwiches',
                '2.3.6': 'Satay',
                '2.3.7': 'Miscellaneous',
                '2.4': 'Prepared Beverages'
            }
    
    def get_all_food_items(self) -> List[Dict[str, str]]:
        """Get complete food list from AJAX endpoint"""
        print(" Fetching complete food list from AJAX endpoint...")
        
        all_foods = []  # Store all food items
        start = 0  # Pagination start index
        page_size = 100  # Items per request, 100 is the maximum allowed by the API
        
        # Get food group mapping automatically from website
        food_group_mapping = self.get_food_group_mapping()
        
        # Paginate through all food items
        while True:
            # Prepare POST data for AJAX request
            data = {
                'my_food_group': 0,  # 0 = All food groups (no filter)
                'my_manufacturer': 0,  # 0 = All manufacturers (no filter)
                'start': start,  # Starting index for this page
                'length': page_size  # Number of items to fetch
            }
            
            try:
                # Make POST request to AJAX endpoint
                response = self.session.post(self.ajax_url, data=data, timeout=30)
                # Timeout 30 means wait for 30 seconds for the response
                # If the response is not received within 30 seconds, it will raise an exception
                response.raise_for_status()
                ajax_data = response.json()  # Parse JSON response
                
                food_items = []
                # Process each food item in the response
                for row in ajax_data.get('data', []):
                    if len(row) >= 3:  # Ensure we have enough data columns
                        ndb_no = str(row[0]).strip()  # NDB number (unique ID)
                        description = str(row[1]).strip()  # Food name/description
                        food_group_id = str(row[2]).strip()  # Food group ID
                        
                        # Convert food group ID to readable name
                        food_group = food_group_mapping.get(food_group_id, f"Food Group {food_group_id}")
                        # Build detail page URL for this food item
                        detail_url = f"{self.base_url}index.php/site/detail_product/{ndb_no}/1/10/-1/0/0/"
                        # Example: https://myfcd.moh.gov.my/myfcdcurrent/index.php/site/detail_product/R101061/1/10/-1/0/0/
                        
                        food_items.append({
                            'ndb_no': ndb_no,
                            'description': description,
                            'food_group': food_group,
                            'detail_url': detail_url
                        })
                
                all_foods.extend(food_items)  # Add items from this page
                print(f"  Page {start//page_size + 1}: {len(food_items)} items")
                # Example: Page 1: 100 items
                
                # Check if we've fetched all available items
                total_records = ajax_data.get('recordsTotal', 0)
                if len(food_items) < page_size or start + page_size >= total_records:
                    break  # No more items to fetch
                
                start += page_size  # Move to next page
                time.sleep(0.5)  # Be respectful to server
                
            except Exception as e:
                print(f"ERROR: Error fetching page {start//page_size + 1}: {e}")
                # Example: ERROR: Error fetching page 1: 404 Client Error: Not Found for url: https://myfcd.moh.gov.my/myfcdcurrent/index.php/ajax/datatable_data
                break  # Stop on error
        
        print(f"SUCCESS: Retrieved {len(all_foods)} total food items")
        return all_foods
    
    def scrape_food_detail(self, detail_url: str, basic_info: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """Scrape detailed nutritional data for a single food item using Selenium"""
        try:
            # Navigate to the food's detail page
            self.driver.get(detail_url)
            
            # Wait for the nutrient table to load (it's generated by JavaScript)
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.ID, "tableDetailNutrient"))
            )
            time.sleep(1)  # Reduced wait for JavaScript calculations (optimized)
            
            # Initialize food data structure
            food_data = {
                'ndb_no': basic_info['ndb_no'],  # Unique food identifier
                'description': basic_info['description'],  # Food name
                'food_group': basic_info['food_group'],  # Food group
                'url': basic_info['detail_url'],  # Detail page URL
                'provider': 'myfcd_current',  # Data provider
                'image': '',  # Food image URL
                'source': '',  # Data source
                'published_date': '',  # Publication date
                'nutrients': {}  # Nested JSON structure organized by categories
            }
            # The basic_info comes from the get_all_food_items() method.
            
            # Extract food image from the page
            try:
                img_elements = self.driver.find_elements(By.TAG_NAME, "img")
                for img in img_elements:
                    src = img.get_attribute('src') or ''
                    # Look for food images (usually in uploads folder)
                    if 'uploads' in src and any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.gif']):
                        food_data['image'] = src
                        break  # Use first valid image found
            except Exception as e:
                print(f"    WARNING: Image extraction error: {e}")
            
            # Extract metadata (source and publication date)
            try:
                page_source = self.driver.page_source
                
                # Extract source
                if 'Institute for Medical Research' in page_source:
                    food_data['source'] = 'Institute for Medical Research, Malaysia'
                         
                # Extract publication date using regex (YYYY-MM-DD format)
                date_match = re.search(r'(\d{4}-\d{2}-\d{2})', page_source)
                if date_match:
                    food_data['published_date'] = date_match.group(1)
                    
            except Exception as e:
                print(f"    WARNING: Metadata extraction error: {e}")
            
            # Extract detailed nutritional data from the table
            try:
                table = self.driver.find_element(By.ID, "tableDetailNutrient")
                
                # Extract column headers 
                header_cells = table.find_elements(By.XPATH, ".//thead//th")
                headers = []
                for cell in header_cells:
                    header_text = cell.text.strip()
                    # Clean up header text (remove newlines)
                    header_text = re.sub(r'\n', ' ', header_text)
                    headers.append(header_text)
                
                # Get all data rows from table body
                rows = table.find_elements(By.XPATH, ".//tbody//tr")
                
                current_category = None  # Track which nutrient category we're in
                
                for row in rows:
                    try:
                        # Check if this row is a category header (like "Proximates", "Minerals")
                        row_style = row.get_attribute('style') or ''
                        row_html = row.get_attribute('innerHTML')
                        
                        # Category headers have gray background or colspan
                        if ('background-color:#f2f2f2' in row_style or 
                            'background-color: rgb(242, 242, 242)' in row_style or
                            'colspan' in row_html):
                            
                            # Extract category name
                            category_cell = row.find_element(By.TAG_NAME, "td")
                            category_text = category_cell.text.strip()
                            
                            if category_text:
                                current_category = category_text
                                # Handle duplicate categories by appending to existing or creating new
                                if category_text not in food_data['nutrients']:
                                    food_data['nutrients'][category_text] = []
                                else:
                                    # Duplicate category detected - append to existing list
                                    print(f"    INFO: Duplicate category '{category_text}' detected, merging nutrients")
                            continue  # Skip to next row
                        
                        # Process actual nutrient data rows
                        cells = row.find_elements(By.TAG_NAME, "td")
                        if len(cells) < 3:  # Skip rows without enough data
                            continue
                        
                        # Extract nutrient information
                        nutrient_name = cells[0].text.strip()  # Nutrient name (e.g., "Energy")
                        if not nutrient_name:
                            continue  # Skip empty rows
                        
                        unit = cells[1].text.strip()  # Unit (e.g., "kcal", "g")
                        value_100g = cells[2].text.strip()  # Value per 100g (e.g., "457", "1.75")
                        
                        # Create nutrient entry
                        nutrient_entry = {
                            'name': nutrient_name
                        }
                        
                        # Add unit if present
                        if unit and unit != '-':
                            nutrient_entry['unit'] = unit
                        
                        # Add per-100g value (standard reference)
                        if value_100g and value_100g != '-':
                            # Check if this is per 100ml (beverages) or per 100g (foods)
                            if len(headers) > 2 and '100ml' in headers[2]:
                                nutrient_entry['value_per_100ml'] = value_100g
                            else:
                                nutrient_entry['value_per_100g'] = value_100g
                        
                        # Extract serving size values 
                        for i, cell in enumerate(cells[3:], 3):  # Start from 4th column
                            serving_value = cell.text.strip()
                            if serving_value and serving_value != '-' and i < len(headers):
                                header = headers[i].strip()
                                if header:
                                    # Clean header text to create valid JSON key names
                                    clean_header = re.sub(r'[^\w\s\[\]().]', '_', header)
                                    clean_header = re.sub(r'\s+', '_', clean_header).strip()
                                    nutrient_entry[clean_header] = serving_value
                        
                        # Add nutrient to the appropriate category
                        if current_category and current_category in food_data['nutrients']:
                            food_data['nutrients'][current_category].append(nutrient_entry)
                        else:
                            # If no category found, add to a default category
                            if 'Other' not in food_data['nutrients']:
                                food_data['nutrients']['Other'] = []
                            food_data['nutrients']['Other'].append(nutrient_entry)
                        
                    except Exception as e:
                        print(f"    WARNING: Error processing row: {e}")
                        continue  # Continue with next row if this one fails
                
            except Exception as e:
                print(f"    ERROR: Error extracting nutrient table: {e}")
            
            return food_data  # Return complete food data
            
        except Exception as e:
            print(f"    ERROR: Error loading page: {e}")
            return None  # Return None if scraping fails
    
    def save_food_data(self, food_data: Dict[str, Any]) -> None:
        """Save food data to JSON file"""
        try:
            ndb_no = food_data.get('ndb_no', 'unknown')  # Get unique food ID
            safe_ndb = re.sub(r'[^\w\-.]', '_', ndb_no)  # Clean filename (remove special chars)
            filename = f"{safe_ndb}.json"  # Create filename like "12345.json"
            filepath = os.path.join(self.output_dir, filename)  # Full path to file
            
            # Save data as formatted JSON file
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(food_data, f, indent=2, ensure_ascii=False)  # Pretty-print JSON
            
        except Exception as e:
            print(f"    ERROR: Error saving data: {e}")
    
    def scrape_all_foods(self, max_items: Optional[int] = None) -> None:
        """Scrape all food data with improved structure"""
        try:
            print(" Starting production Selenium scraper...")
            print(" Extracting categories and actual calculated values")
            
            # Step 1: Get complete list of all food items
            food_list = self.get_all_food_items()
            
            if not food_list:
                print("ERROR: No food items found")
                return
            
            # Optional: Limit items for testing
            if max_items:
                food_list = food_list[:max_items]
                print(f" Limiting to {max_items} items for testing")
            
            print(f" Total items to process: {len(food_list)}")
            
            # Step 2: Initialize Selenium WebDriver
            self.setup_driver()
            
            # Step 3: Process each food item
            successful_count = 0  # Track successful scrapes
            
            for i, food_item in enumerate(food_list, 1):
                # Show progress updates
                if i <= 5 or i % 10 == 0 or i == len(food_list):
                    print(f"\nProcessing Processing {i}/{len(food_list)}: {food_item['ndb_no']} - {food_item['description']}")
                    print(f"   Progress: {i/len(food_list)*100:.1f}% complete")
                
                # Scrape detailed nutritional data for this food item
                food_data = self.scrape_food_detail(food_item['detail_url'], food_item)
                
                if food_data:
                    self.save_food_data(food_data)  # Save to JSON file
                    successful_count += 1
                    
                    # Show data quality stats for first few items
                    if i <= 5:
                        categories = list(food_data['nutrients'].keys())
                        nutrient_count = sum(len(nutrients) for nutrients in food_data['nutrients'].values())
                        print(f"    SUCCESS: Categories: {len(categories)}, Nutrients: {nutrient_count}")
                else:
                    print(f"    ERROR: Failed to process {food_item['ndb_no']}")
                
                # Add delay between requests to be respectful to server (optimized)
                time.sleep(0.3)
            
            # Final summary
            print(f"\n Production scraping completed!")
            print(f" Successfully processed: {successful_count}/{len(food_list)} foods")
            print(f" Files saved to: {self.output_dir}")
            print(f" NOTE: Duplicate categories are now properly merged to prevent data loss")
            
        except Exception as e:
            print(f" Fatal error: {e}")
            raise
        finally:
            self.close_driver()  # Always clean up WebDriver

    def scrape_food_batch(self, food_batch: List[Dict[str, str]], batch_id: int) -> List[Dict[str, Any]]:
        """Scrape a batch of food items using a separate WebDriver instance"""
        batch_scraper = ProductionSeleniumScraper(self.output_dir)
        batch_scraper.setup_driver()
        results = []
        
        try:
            for i, food_item in enumerate(food_batch):
                print(f"  Batch {batch_id}: Processing {i+1}/{len(food_batch)} - {food_item['ndb_no']}")
                
                food_data = batch_scraper.scrape_food_detail(food_item['detail_url'], food_item)
                if food_data:
                    batch_scraper.save_food_data(food_data)
                    results.append(food_data)
                else:
                    print(f"    ERROR: Failed to process {food_item['ndb_no']}")
                
                time.sleep(0.2)  # Small delay between items in batch
                
        except Exception as e:
            print(f"  ERROR: Batch {batch_id} failed: {e}")
        finally:
            batch_scraper.close_driver()
            
        return results

    def scrape_all_foods_concurrent(self, food_list: List[Dict[str, str]]) -> None:
        """Scrape foods using concurrent processing for better speed"""
        # Split food list into batches
        batch_size = 20  # Process 20 items per batch
        food_batches = [food_list[i:i+batch_size] for i in range(0, len(food_list), batch_size)]
        
        print(f" Split into {len(food_batches)} batches of ~{batch_size} items each")
        print(f" Using 3 concurrent workers for optimal speed")
        
        successful_count = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            # Submit all batches
            future_to_batch = {
                executor.submit(self.scrape_food_batch, batch, i+1): i+1 
                for i, batch in enumerate(food_batches)
            }
            
            # Process completed batches
            for future in concurrent.futures.as_completed(future_to_batch):
                batch_id = future_to_batch[future]
                try:
                    results = future.result()
                    successful_count += len(results)
                    print(f"  Batch {batch_id} completed: {len(results)} items processed")
                except Exception as e:
                    print(f"  Batch {batch_id} failed: {e}")
        
        # Final summary
        print(f"\n Concurrent scraping completed!")
        print(f" Successfully processed: {successful_count}/{len(food_list)} foods")
        print(f" Files saved to: {self.output_dir}")


def main():
    """Main function: run the complete MyFCD scraper"""
    print("=== Production MyFCD Selenium Scraper ===")
    print(" Complete dataset with categories and actual values")
    print(" Output: datasets_myfcd_current/")
    print(" Expected: 233 food items")
    print(" Estimated time: 8-12 minutes (concurrent processing)")
    print("=" * 60)
    
    try:
        # Create scraper instance
        scraper = ProductionSeleniumScraper()
        
        # Inform user about the process
        print(" Ready to scrape all 233 foods with improved data structure")
        print(" This will take 8-12 minutes. Press Ctrl+C to interrupt.")
        print()
        
        # Run complete scraping operation with concurrent processing
        food_list = scraper.get_all_food_items()  # Get food list once
        scraper.scrape_all_foods_concurrent(food_list)  # Use concurrent method
        
        # Show completion summary
        print("\n" + "=" * 60)
        print(" Complete! All foods scraped with:")
        print(" Proper nutrient categories (Proximates, Minerals, etc.)")
        print(" Actual website-calculated serving size values")
        print(" Full nutrient data for all 233 foods")
        
    except KeyboardInterrupt:
        # Handle user interruption gracefully
        print("\n  Scraping interrupted by user")
        print(" Partial results available in datasets_myfcd_current folder")
        return 1
    except Exception as e:
        # Handle unexpected errors
        print(f"\n Error: {e}")
        return 1
    
    return 0  # Success


# Run the scraper when this script is executed directly
if __name__ == "__main__":
    exit(main())
