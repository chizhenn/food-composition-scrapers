#!/usr/bin/env python3

import json
import os
import stat
import time
import re
import concurrent.futures

import requests

from typing import Dict, List, Optional, Any

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from webdriver_manager.chrome import ChromeDriverManager


class ProductionSeleniumScraper:
    """
    Production Selenium-based scraper for complete MyFCD Industry data
    
    This class implements a comprehensive web scraper that:
    1. Fetches the complete list of foods from MyFCD Industry database
    2. Scrapes detailed nutritional information for each food item
    3. Handles dynamic content that requires JavaScript execution
    4. Saves structured data in JSON format
    
    The scraper uses a hybrid approach:
    - HTTP requests for initial data fetching (faster)
    - Selenium WebDriver for JavaScript-heavy detail pages
    """
    
    def __init__(self, output_dir: str = "datasets_myfcd_industry"):
        """Initialize scraper with URLs and output directory"""
        self.base_url = "https://myfcd.moh.gov.my/myfcdindustri/"
        self.ajax_url = "https://myfcd.moh.gov.my/myfcdindustri/static/DataTables-1.10.12/examples/server_side/scripts/server_processing.php"
        self.output_dir = output_dir
        self.driver = None
        
        os.makedirs(self.output_dir, exist_ok=True)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
            'Connection': 'keep-alive',
            'Accept-Encoding': 'gzip, deflate'
        })
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=20,
            pool_maxsize=20,
            max_retries=3
        )
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)
    
    def setup_driver(self) -> None:
        """Set up Selenium WebDriver with performance optimizations"""
        chrome_options = Options()
        # Performance optimizations
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--disable-web-security')
        chrome_options.add_argument('--allow-running-insecure-content')
        # Speed optimizations
        chrome_options.add_argument('--disable-images')
        chrome_options.add_argument('--disable-javascript')
        chrome_options.add_argument('--disable-plugins')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-background-timer-throttling')
        chrome_options.add_argument('--disable-backgrounding-occluded-windows')
        chrome_options.add_argument('--disable-renderer-backgrounding')
        chrome_options.add_argument('--disable-features=TranslateUI')
        chrome_options.add_argument('--disable-ipc-flooding-protection')
        
        try:
            try:
                driver_path = ChromeDriverManager().install()
                os.chmod(driver_path, stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
                service = webdriver.chrome.service.Service(driver_path)
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            except:
                print("WARNING: ChromeDriverManager failed, trying system driver...")
                self.driver = webdriver.Chrome(options=chrome_options)
            
            # Reduced wait times for faster processing
            self.driver.implicitly_wait(2)
            print("SUCCESS: Selenium WebDriver initialized with performance optimizations")
        except Exception as e:
            print(f"ERROR: Failed to initialize WebDriver: {e}")
            raise
    
    def close_driver(self) -> None:
        """Clean up WebDriver to free system resources"""
        if self.driver:
            self.driver.quit()
    
    def get_food_group_mapping(self) -> Dict[str, str]:
        """Extract food group names from website dropdown options"""
        try:
            print(" Getting latest food group names from website...")
            response = self.session.get(self.base_url, timeout=10)
            response.raise_for_status()
            
            import re
            pattern = r'<option value="([^"]+)"[^>]*>([^<]+)</option>'
            matches = re.findall(pattern, response.text)
            
            mapping = {}
            for value, text in matches:
                if re.match(r'^[\d.]+$', value) and value != '0':
                    mapping[value] = text.strip()
            
            if mapping:
                print(f" SUCCESS: Found {len(mapping)} food groups automatically")
                return mapping
            else:
                raise Exception("No food groups found in HTML")
                
        except Exception as e:
            print(f" WARNING: Auto-mapping failed ({e}), using fallback...")
            return {
                '-1': 'Ungrouped',
                '1': 'Cereals and grain products',
                '2': 'Nuts, seeds and products',
                '3': 'Legumes and legume products',
                '4': 'Vegetables and vegetable products',
                '5': 'Fruits and fruit products',
                '6': 'Sugars and syrups',
                '7': 'Meat and meat products',
                '8': 'Eggs',
                '9': 'Milk and milk products',
                '10': 'Fish, shellfish and products',
                '11': 'Oils and fats',
                '12': 'Beverages',
                '13': 'Miscellaneous',
                '14': 'Starchy roots, tubers and products',
                '15': 'Ice cream and ice confection',
                '16': 'Chocolate and chocolate confectionery products',
                '17': 'Seasoning',
                '18': 'Sweets',
                '19': 'Snacks',
                '20': 'Franchised Food and Beverages',
                '21': 'Fast Foods'
            }
    
    def get_all_food_items(self) -> List[Dict[str, str]]:
        """Get complete food list from AJAX endpoint with optimized fetching"""
        print(" Fetching complete food list from AJAX endpoint...")
        
        all_foods = []
        start = 0
        page_size = 200  # Increased page size for fewer requests
        
        food_group_mapping = self.get_food_group_mapping()
        
        while True:
            data = {
                'my_food_group': 0,
                'my_manufacturer': 0,
                'start': start,
                'length': page_size
            }
            
            try:
                # Reduced timeout and added retry logic
                response = self.session.post(self.ajax_url, data=data, timeout=10)
                response.raise_for_status()
                ajax_data = response.json()
                
                food_items = []
                for row in ajax_data.get('data', []):
                    if len(row) >= 3:
                        ndb_no = str(row[0]).strip()
                        description = str(row[1]).strip()
                        food_group_id = str(row[2]).strip()
                        
                        food_group = food_group_mapping.get(food_group_id, f"Food Group {food_group_id}")
                        detail_url = f"{self.base_url}index.php/site/detail_product/{ndb_no}/1/10/-1/0/0/"
                        
                        food_items.append({
                            'ndb_no': ndb_no,
                            'description': description,
                            'food_group': food_group,
                            'detail_url': detail_url
                        })
                
                all_foods.extend(food_items)
                print(f"  Page {start//page_size + 1}: {len(food_items)} items")
                
                total_records = ajax_data.get('recordsTotal', 0)
                if len(food_items) < page_size or start + page_size >= total_records:
                    break
                
                start += page_size
                time.sleep(0.1)
                
            except Exception as e:
                print(f"ERROR: Error fetching page {start//page_size + 1}: {e}")
                # Retry logic for failed requests
                if start < 1000:  # Only retry for first few pages
                    print("  Retrying in 2 seconds...")
                    time.sleep(2)
                    continue
                break
        
        print(f"SUCCESS: Retrieved {len(all_foods)} total food items")
        return all_foods
    
    def scrape_food_detail(self, detail_url: str, basic_info: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """Scrape detailed food information using Selenium with performance optimizations"""
        try:
            self.driver.get(detail_url)
            
            # Reduced wait time and more efficient waiting
            WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located((By.ID, "tableDetailNutrient"))
            )
            
            food_data = {
                'ndb_no': basic_info['ndb_no'],
                'description': basic_info['description'],
                'food_group': basic_info['food_group'],
                'url': basic_info['detail_url'],
                'provider': 'myfcd_industry',
                'image': '',
                'source': '',
                'published_date': '',
                'nutrients': {}
            }
            try:
                img_elements = self.driver.find_elements(By.TAG_NAME, "img")
                for img in img_elements:
                    src = img.get_attribute('src') or ''
                    if 'uploads' in src and any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.gif']):
                        food_data['image'] = src
                        break
            except Exception as e:
                print(f"    WARNING: Image extraction error: {e}")
            
            try:
                table_rows = self.driver.find_elements(By.XPATH, "//table//tr")
                for row in table_rows:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if len(cells) >= 3:
                        header = cells[0].text.strip()
                        if header.lower() == 'source':
                            source_text = cells[2].text.strip()
                            if source_text:
                                food_data['source'] = source_text
                            break
                
                page_source = self.driver.page_source
                date_match = re.search(r'(\d{4}-\d{2}-\d{2})', page_source)
                if date_match:
                    food_data['published_date'] = date_match.group(1)
                    
            except Exception as e:
                print(f"    WARNING: Metadata extraction error: {e}")
            
            try:
                table = self.driver.find_element(By.ID, "tableDetailNutrient")
                
                header_cells = table.find_elements(By.XPATH, ".//thead//th")
                headers = []
                for cell in header_cells:
                    header_text = cell.text.strip()
                    header_text = re.sub(r'\n', ' ', header_text)
                    headers.append(header_text)
                
                rows = table.find_elements(By.XPATH, ".//tbody//tr")
                
                current_category = None
                
                for row in rows:
                    try:
                        # More efficient category detection
                        row_style = row.get_attribute('style') or ''
                        if ('background-color:#f2f2f2' in row_style or 
                            'background-color: rgb(242, 242, 242)' in row_style):
                            
                            category_cell = row.find_element(By.TAG_NAME, "td")
                            category_text = category_cell.text.strip()
                            
                            if category_text:
                                current_category = category_text
                                if category_text not in food_data['nutrients']:
                                    food_data['nutrients'][category_text] = []
                                else:
                                    print(f"    INFO: Duplicate category '{category_text}' detected, merging nutrients")
                            continue
                        
                        cells = row.find_elements(By.TAG_NAME, "td")
                        if len(cells) < 3:
                            continue
                        
                        nutrient_name = cells[0].text.strip()
                        if not nutrient_name:
                            continue
                        
                        unit = cells[1].text.strip()
                        value_100g = cells[2].text.strip()
                        nutrient_entry = {
                            'name': nutrient_name
                        }
                        
                        if unit and unit != '-':
                            nutrient_entry['unit'] = unit
                        
                        if value_100g and value_100g != '-':
                            if len(headers) > 2 and '100ml' in headers[2]:
                                nutrient_entry['value_per_100ml'] = value_100g
                            else:
                                nutrient_entry['value_per_100g'] = value_100g
                        
                        for i, cell in enumerate(cells[3:], 3):
                            serving_value = cell.text.strip()
                            if serving_value and serving_value != '-' and i < len(headers):
                                header = headers[i].strip()
                                if header:
                                    clean_header = re.sub(r'[^\w\s\[\]().]', '_', header)
                                    clean_header = re.sub(r'\s+', '_', clean_header).strip()
                                    nutrient_entry[clean_header] = serving_value
                        
                        if current_category and current_category in food_data['nutrients']:
                            food_data['nutrients'][current_category].append(nutrient_entry)
                        else:
                            if 'Other' not in food_data['nutrients']:
                                food_data['nutrients']['Other'] = []
                            food_data['nutrients']['Other'].append(nutrient_entry)
                        
                    except Exception as e:
                        print(f"    WARNING: Error processing row: {e}")
                        continue
                
            except Exception as e:
                print(f"    ERROR: Error extracting nutrient table: {e}")
            
            return food_data
            
        except Exception as e:
            print(f"    ERROR: Error loading page: {e}")
            return None
    
    def save_food_data(self, food_data: Dict[str, Any]) -> None:
        """Save food data to JSON file"""
        try:
            ndb_no = food_data.get('ndb_no', 'unknown')
            safe_ndb = re.sub(r'[^\w\-.]', '_', ndb_no)
            filename = f"{safe_ndb}.json"
            filepath = os.path.join(self.output_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(food_data, f, indent=2, ensure_ascii=False)
            
        except Exception as e:
            print(f"    ERROR: Error saving data: {e}")
    
    def scrape_all_foods(self, max_items: Optional[int] = None) -> None:
        """Scrape all food data with improved structure"""
        try:
            print(" Starting production Selenium scraper...")
            print(" Extracting categories and actual calculated values")
            
            food_list = self.get_all_food_items()
            
            if not food_list:
                print("ERROR: No food items found")
                return
            
            if max_items:
                food_list = food_list[:max_items]
                print(f" Limiting to {max_items} items for testing")
            
            print(f" Total items to process: {len(food_list)}")
            
            self.setup_driver()
            
            successful_count = 0
            
            for i, food_item in enumerate(food_list, 1):
                if i <= 5 or i % 20 == 0 or i == len(food_list):
                    print(f"\nProcessing {i}/{len(food_list)}: {food_item['ndb_no']} - {food_item['description']}")
                    print(f"   Progress: {i/len(food_list)*100:.1f}% complete")
                
                food_data = self.scrape_food_detail(food_item['detail_url'], food_item)
                
                if food_data:
                    self.save_food_data(food_data)
                    successful_count += 1
                    
                    if i <= 5:
                        categories = list(food_data['nutrients'].keys())
                        nutrient_count = sum(len(nutrients) for nutrients in food_data['nutrients'].values())
                        print(f"    SUCCESS: Categories: {len(categories)}, Nutrients: {nutrient_count}")
                
                time.sleep(0.02)
            
            print(f"\n Production scraping completed!")
            print(f" Successfully processed: {successful_count}/{len(food_list)} foods")
            print(f" Files saved to: {self.output_dir}")
            print(f" NOTE: Duplicate categories are now properly merged to prevent data loss")
            
        except Exception as e:
            print(f" Fatal error: {e}")
            raise
        finally:
            self.close_driver()

    def scrape_food_batch(self, food_batch: List[Dict[str, str]], batch_id: int) -> List[Dict[str, Any]]:
        """Scrape a batch of food items using a separate WebDriver instance with optimizations"""
        batch_scraper = ProductionSeleniumScraper(self.output_dir)
        batch_scraper.setup_driver()
        results = []
        
        try:
            for i, food_item in enumerate(food_batch):
                if i % 5 == 0:
                    print(f"  Batch {batch_id}: Processing {i+1}/{len(food_batch)} - {food_item['ndb_no']}")
                
                food_data = batch_scraper.scrape_food_detail(food_item['detail_url'], food_item)
                if food_data:
                    batch_scraper.save_food_data(food_data)
                    results.append(food_data)
                
                time.sleep(0.01)
                
        except Exception as e:
            print(f"  ERROR: Batch {batch_id} failed: {e}")
        finally:
            batch_scraper.close_driver()
            
        return results

    def scrape_all_foods_concurrent(self, food_list: List[Dict[str, str]]) -> None:
        """Scrape foods using optimized concurrent processing for maximum speed"""
        batch_size = 25
        food_batches = [food_list[i:i+batch_size] for i in range(0, len(food_list), batch_size)]
        
        print(f" Split into {len(food_batches)} batches of ~{batch_size} items each")
        print(f" Using 8 concurrent workers for maximum speed")
        
        successful_count = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            future_to_batch = {
                executor.submit(self.scrape_food_batch, batch, i+1): i+1 
                for i, batch in enumerate(food_batches)
            }
            for future in concurrent.futures.as_completed(future_to_batch):
                batch_id = future_to_batch[future]
                try:
                    results = future.result()
                    successful_count += len(results)
                    print(f"  Batch {batch_id} completed: {len(results)} items processed")
                except Exception as e:
                    print(f"  Batch {batch_id} failed: {e}")
        
        print(f"\n Concurrent scraping completed!")
        print(f" Successfully processed: {successful_count}/{len(food_list)} foods")
        print(f" Files saved to: {self.output_dir}")


def main():
    """Main function to run production scraper"""
    print("=== Production MyFCD Industry Selenium Scraper ===")
    print(" Complete dataset with categories and actual values")
    print(" Output: datasets_myfcd_industry/")
    print(" Source: https://myfcd.moh.gov.my/myfcdindustri/")
    print(" Estimated time: 6-10 minutes (optimized concurrent processing)")
    print("=" * 60)
    
    try:
        scraper = ProductionSeleniumScraper()
        
        print(" Ready to scrape all industry foods with improved data structure")
        print(" This will take 6-10 minutes. Press Ctrl+C to interrupt.")
        print()
        
        food_list = scraper.get_all_food_items()
        scraper.scrape_all_foods_concurrent(food_list)
        print("\n" + "=" * 60)
        print(" Complete! All foods scraped with:")
        print(" Proper nutrient categories (Proximates, Minerals, etc.)")
        print(" Actual website-calculated serving size values")
        print(" Full nutrient data for all industry foods")
        
    except KeyboardInterrupt:
        print("\n  Scraping interrupted by user")
        print(" Partial results available in datasets_myfcd_industry folder")
        return 1
    except Exception as e:
        print(f"\n Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
