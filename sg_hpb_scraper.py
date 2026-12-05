#!/usr/bin/env python3
"""
Singapore HPB Food Composition Database Scraper

This scraper extracts food composition data from the HPB website including:
- Basic food information (name, group, serving size)
- Nutritional values per serving
- Detailed nutrient breakdown

Architecture:
- Uses Playwright for browser automation (handles JavaScript-rendered content)
- Implements unlimited retry logic for network resilience
- Batch processes newly discovered foods for speed optimization
- Validates data to prevent stale/cached content issues
"""

import json
import os
import re
import asyncio
from typing import Dict, List, Optional, Any
from playwright.async_api import async_playwright

class SGHPBScraper:
    """Main scraper class that handles all data extraction operations"""
    
    def __init__(self, output_dir: str = "datasets_sg_hpb"):
        """
        Initialize the scraper with output directory
        
        Args:
            output_dir: Path where JSON files will be saved (one file per food item)
        """
        self.base_url = "https://focos.hpb.gov.sg/eservices/ENCF/"
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)  # Create directory if it doesn't exist
        self.all_nutrients = []  # Will be dynamically populated from website dropdown
    
    async def setup_browser(self):
        """
        Initialize Playwright browser with optimized settings
        
        Why Playwright?
        - Handles JavaScript-rendered content (website loads data dynamically)
        - Provides reliable element waiting mechanisms
        - Better than requests + BeautifulSoup for modern websites
        """
        # Start Playwright
        self.playwright = await async_playwright().start()
        
        # Launch Chromium browser in headless mode (no visible window)
        self.browser = await self.playwright.chromium.launch(headless=True)
        
        # Create browser context with realistic user agent
        # This helps avoid detection as a bot
        self.context = await self.browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        )
        
        # Create new page (tab) for scraping
        self.page = await self.context.new_page()
        
        # Set default timeout to 60 seconds (some operations can be slow)
        self.page.set_default_timeout(60000)
    
    async def close_browser(self):
        """
        Clean up browser resources
        Always call this in finally block to prevent resource leaks
        """
        if self.page:
            await self.page.close()
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()
    
    async def get_all_nutrients_from_website(self) -> List[str]:
        """
        Dynamically fetch all available nutrients from the website's dropdown
        
        Why dynamic?
        - Website may add new nutrients over time
        - No need to hardcode the list
        - Automatically stays up-to-date
        
        Returns:
            List of nutrient names (e.g., ['ALA', 'Vitamin D', 'Calcium', ...])
        """
        attempt = 0
        # Unlimited retry loop - keeps trying until successful
        while True:
            try:
                # Navigate to main page
                # 'domcontentloaded' = don't wait for images/styles, just HTML
                await self.page.goto(self.base_url, wait_until='domcontentloaded')
                
                # Wait for dropdown to be visible (smart waiting, not fixed delay)
                # This ensures the element is ready before we interact with it
                await self.page.wait_for_selector('#ddlNutrient', state='visible', timeout=5000)
                
                # Get all <option> elements from the dropdown
                nutrient_options = await self.page.query_selector_all('#ddlNutrient option')
                nutrients = []
                
                # Extract text from each option
                for option in nutrient_options:
                    value = await option.get_attribute('value')
                    text = (await option.inner_text()).strip()
                    
                    # Skip empty/default options like '-Select-' and 'All'
                    if value and value != 'All' and text and text != '-Select-':
                        nutrients.append(text)
                
                # Validate we got some nutrients (sanity check)
                if len(nutrients) == 0:
                    raise Exception("No nutrients found in dropdown")
                
                print(f"Found {len(nutrients)} nutrients from website")
                return nutrients
            
            except Exception as e:
                # If anything fails, retry after 3 seconds
                attempt += 1
                print(f"  Retry {attempt} for getting nutrients (waiting 3s...): {e}")
                await asyncio.sleep(3)
                continue  # Go back to while True
    
    async def get_all_food_items(self) -> List[Dict[str, Any]]:
        """
        Get all food items from main search (with "All" filter)
        
        Note: Not all foods appear here! Some only show in nutrient-specific searches.
        This gets the "initial" food list (~109 items typically).
        
        Returns:
            List of food dictionaries with basic info and checkbox_id for detail extraction
        """
        print("Getting all food items...")
        
        attempt = 0
        while True:  # Unlimited retry
            try:
                # Navigate to main page
                await self.page.goto(self.base_url, wait_until='domcontentloaded')
                
                # Wait for search button to be visible, then click
                # Smart waiting ensures button is ready
                await self.page.wait_for_selector('#btnSearch', state='visible')
                await self.page.click('#btnSearch')
                
                # Wait for results table to load (1.5s is usually enough)
                await asyncio.sleep(1.5)
                
                # Find the results table (website has multiple tables)
                # We identify it by having >100 rows (the main results table is large)
                tables = await self.page.query_selector_all('table')
                results_table = None
                for table in tables:
                    rows = await table.query_selector_all('tr')
                    if len(rows) > 100:  # Main results table has many rows
                        results_table = table
                        break
                
                if not results_table:
                    raise Exception("Results table not found")
                
                # Parse each row in the table
                rows = await results_table.query_selector_all('tr')
                all_foods = []
                food_count = 0
                
                for row in rows:
                    # Each food row has 5 cells: [checkbox, name, group, subgroup, serving]
                    cells = await row.query_selector_all('td')
                    if len(cells) != 5:
                        continue  # Skip header rows or invalid rows
                    
                    # First cell contains a checkbox (used later to get food details)
                    checkbox = await cells[0].query_selector('input[type="checkbox"]')
                    if not checkbox:
                        continue  # Skip if no checkbox
                    
                    # Extract checkbox ID (important! used to select this food later)
                    checkbox_id = await checkbox.get_attribute('id')
                    
                    # Extract food name from second cell
                    food_name = (await cells[1].inner_text()).strip()
                    
                    # Skip invalid entries (empty or multi-line names)
                    if not food_name or '\n' in food_name:
                        continue
                    
                    # Extract additional info from remaining cells
                    food_group = (await cells[2].inner_text()).strip()
                    food_sub_group = (await cells[3].inner_text()).strip()
                    serving_info = (await cells[4].inner_text()).strip()
                    
                    # Parse serving info which is like "Slice (7.9g)"
                    # We want to split it into measure and weight
                    household_measure = serving_info
                    per_serving = ""
                    # Regex: (.+?)\s* = measure (everything before last parentheses)
                    # \(([^)]+)\)$ = LAST set of parentheses ($ anchors to end)
                    match = re.match(r'(.+?)\s*\(([^)]+)\)$', serving_info)
                    if match:
                        # Check if there are multiple parentheses by looking for another '(' before the match
                        full_text = match.group(1).strip()
                        weight = match.group(2).strip()
                        
                        # If full_text contains '(', it means there are nested parentheses
                        # In that case, full_text includes the size info we want to keep
                        household_measure = full_text  # "Slice" or "Bowl-soup (16 and 1/2 cm)"
                        per_serving = weight  # "7.9g" or "528g"
                    
                    # Add to list
                    food_count += 1
                    all_foods.append({
                        'food_id': str(food_count),
                        'food_name': food_name,
                        'food_group': food_group,
                        'food_sub_group': food_sub_group,
                        'per_serving': per_serving,
                        'household_measure': household_measure,
                        'checkbox_id': checkbox_id  # Critical for detail extraction!
                    })
                
                print(f"Found {len(all_foods)} food items")
                return all_foods
            
            except Exception as e:
                attempt += 1
                print(f"  Retry {attempt} for getting food items (waiting 3s...): {e}")
                await asyncio.sleep(3)
                continue
    
    async def get_food_details(self, food_item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get detailed information for a single food item
        
        This function navigates the website's UI to select ONE food and view its details page.
        It extracts: description, alternate name, edible portion, and values_per_serving.
        
        Args:
            food_item: Dict with at least 'checkbox_id' and 'food_name'
        
        Returns:
            Same dict with added fields: description, alternate name, edible portion, values_per_serving
        """
        attempt = 0
        while True:  # Unlimited retry
            try:
                # Start fresh - navigate to main page
                await self.page.goto(self.base_url, wait_until='domcontentloaded')
                
                # Click search to load the food list
                await self.page.wait_for_selector('#btnSearch', state='visible')
                await self.page.click('#btnSearch')
                await asyncio.sleep(0.8)  # Wait for list to load
                
                # Uncheck all checkboxes (ensure clean state)
                # This prevents selecting multiple foods at once
                checkboxes = await self.page.query_selector_all('input[type="checkbox"][id*="gvData"]')
                for cb in checkboxes:
                    if await cb.is_checked():
                        await cb.click()
                
                # Click ONLY this food's checkbox
                # checkbox_id was saved earlier (e.g., 'gvData_chk_1')
                checkbox = await self.page.query_selector(f'#{food_item["checkbox_id"]}')
                if checkbox:
                    await checkbox.click()
                else:
                    raise Exception(f"Checkbox not found for {food_item['food_name']}")
                
                # Click Confirm button to view details
                await self.page.click('#btnConfirm')
                
                # Wait for detail table to appear
                await self.page.wait_for_selector('#lblTable', state='visible', timeout=10000)
                
                # CRITICAL: Wait for network to settle
                # This ensures we get FRESH data, not stale/cached content
                # Without this, we might extract the wrong food's data!
                try:
                    await self.page.wait_for_load_state('networkidle', timeout=3000)
                except:
                    # If networkidle times out, fallback to fixed wait
                    await asyncio.sleep(0.5)
                
                # Extract details from the detail page
                detail_span = await self.page.query_selector('#lblTable')
                if detail_span:
                    # Get the HTML content for parsing
                    html = await detail_span.inner_html()
                    
                    # Sanity check: Ensure we got substantial content
                    if len(html.strip()) < 100:
                        raise Exception("Detail table appears empty or incomplete")

                    # Extract alternate name (if available)
                    # Pattern: <b>Alternate Name:</b> ... <td>ALTERNATE NAME</td>
                    alt_name_match = re.search(r'<b>Alternate Name:</b>.*?<td[^>]*>([^<]+)</td>', html, re.DOTALL)
                    food_item['alternate_name'] = alt_name_match.group(1).strip() if alt_name_match else ""
                    
                    # Extract description using regex
                    # Pattern: <b>Description:</b> ... <td>DESCRIPTION TEXT</td>
                    # re.DOTALL allows . to match newlines
                    desc_match = re.search(r'<b>Description:</b>.*?<td[^>]*>([^<]+)</td>', html, re.DOTALL)
                    food_item['description'] = desc_match.group(1).strip() if desc_match else ""
                    
                    # Extract edible portion (usually "100%")
                    edible_match = re.search(r'<b>Edible Portion:</b>.*?<td[^>]*>([^<]+)</td>', html, re.DOTALL)
                    food_item['edible_portion'] = edible_match.group(1).strip() if edible_match else "100%"
                    
                    # Extract values_per_serving (nutrition facts per serving)
                    # Example HTML: <td>Energy (kcal)</td><td align="right">42.11 kcal</td>
                    values_per_serving = []
                    
                    # Regex breakdown:
                    # ([^<(]+) = nutrient name (e.g., "Energy")
                    # \(([^)]+)\) = unit in parentheses (e.g., "kcal")
                    # ([^<]+) = value (e.g., "42.11 kcal" or "NA")
                    nutrient_pattern = r'<td[^>]*>([^<(]+)\s*\(([^)]+)\)</td>\s*<td[^>]*align="right">([^<]+)</td>'
                    
                    for match in re.findall(nutrient_pattern, html):
                        name = match[0].strip()  # "Energy"
                        unit = match[1].strip()  # "kcal"
                        value = match[2].strip()  # "42.11 kcal"
                        
                        # Clean value: remove duplicate unit suffix
                        # "42.11 kcal" → "42.11"
                        value_clean = re.sub(r'\s*' + re.escape(unit) + r'\s*$', '', value).strip()
                        
                        # Keep ALL nutrients, even if value is "NA"
                        # User explicitly requested this
                        values_per_serving.append({
                            'name': name,
                            'unit': unit,
                            'value': value_clean
                        })
                    
                    food_item['values_per_serving'] = values_per_serving
                    
                    # Data validation: Ensure we extracted something
                    # If empty, likely means stale data or parsing failed
                    if len(values_per_serving) == 0:
                        raise Exception("No values_per_serving extracted - may be stale data")
                    
                    return food_item
                else:
                    raise Exception("Detail span not found")
            
            except Exception as e:
                # If anything fails, retry indefinitely
                attempt += 1
                print(f"  Retry {attempt} for {food_item['food_name']} (waiting 3s...): {e}")
                await asyncio.sleep(3)
                continue
    
    async def get_food_details_via_nutrient(self, food_item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get detailed info for a newly discovered food (not in main "All" search)
        
        These foods only appear in nutrient-specific searches, so we must:
        1. Search by the nutrient that revealed them
        2. Find them in the results table using saved checkbox_id
        3. Extract their details
        
        Args:
            food_item: Must have 'discovered_via_nutrient' and 'checkbox_id'
        
        Returns:
            Same dict with added detail fields
        """
        attempt = 0
        nutrient_name = food_item.get('discovered_via_nutrient')
        
        if not nutrient_name:
            raise Exception(f"Food {food_item['food_name']} missing 'discovered_via_nutrient' field!")
        
        while True:  # Unlimited retry
            try:
                # Navigate to main page
                await self.page.goto(self.base_url, wait_until='domcontentloaded')
                
                # Search by the SPECIFIC nutrient that revealed this food
                await self.page.wait_for_selector('#ddlNutrient', state='visible')
                await self.page.select_option('#ddlNutrient', label=nutrient_name)
                
                # Click search
                await self.page.wait_for_selector('#btnSearch', state='visible')
                await self.page.click('#btnSearch')
                await asyncio.sleep(1)  # Wait for results
                
                # Now the food should be in the results table
                # Click ONLY this food's checkbox using saved checkbox_id
                checkbox = await self.page.query_selector(f'#{food_item["checkbox_id"]}')
                if checkbox:
                    await checkbox.click()
                else:
                    raise Exception(f"Checkbox {food_item['checkbox_id']} not found in {nutrient_name} search results")
                
                # Click Confirm to view details
                await self.page.click('#btnConfirm')
                await self.page.wait_for_selector('#lblTable', state='visible', timeout=10000)
                
                # Wait for network to settle (fresh data)
                try:
                    await self.page.wait_for_load_state('networkidle', timeout=3000)
                except:
                    await asyncio.sleep(0.5)
                
                # Extract details (same as get_food_details)
                detail_span = await self.page.query_selector('#lblTable')
                if detail_span:
                    html = await detail_span.inner_html()
                    
                    if len(html.strip()) < 100:
                        raise Exception("Detail table appears empty or incomplete")
                    
                    # Extract alternate name
                    alt_name_match = re.search(r'<b>Alternate Name:</b>.*?<td[^>]*>([^<]+)</td>', html, re.DOTALL)
                    food_item['alternate_name'] = alt_name_match.group(1).strip() if alt_name_match else ""
                    
                    # Extract description
                    desc_match = re.search(r'<b>Description:</b>.*?<td[^>]*>([^<]+)</td>', html, re.DOTALL)
                    food_item['description'] = desc_match.group(1).strip() if desc_match else ""
                    
                    # Extract edible portion
                    edible_match = re.search(r'<b>Edible Portion:</b>.*?<td[^>]*>([^<]+)</td>', html, re.DOTALL)
                    food_item['edible_portion'] = edible_match.group(1).strip() if edible_match else "100%"
                    
                    # Extract values_per_serving
                    values_per_serving = []
                    nutrient_pattern = r'<td[^>]*>([^<(]+)\s*\(([^)]+)\)</td>\s*<td[^>]*align="right">([^<]+)</td>'
                    
                    for match in re.findall(nutrient_pattern, html):
                        name = match[0].strip()
                        unit = match[1].strip()
                        value = match[2].strip()
                        value_clean = re.sub(r'\s*' + re.escape(unit) + r'\s*$', '', value).strip()
                        
                        values_per_serving.append({
                            'name': name,
                            'unit': unit,
                            'value': value_clean
                        })
                    
                    food_item['values_per_serving'] = values_per_serving
                    
                    if len(values_per_serving) == 0:
                        raise Exception("No values_per_serving extracted - may be stale data")
                    
                    return food_item
                else:
                    raise Exception("Detail span not found")
            
            except Exception as e:
                attempt += 1
                print(f"  Retry {attempt} for {food_item['food_name']} via {nutrient_name} (waiting 3s...): {e}")
                await asyncio.sleep(3)
                continue
    
    async def get_nutrient_data(self, nutrient_name: str) -> Dict[str, Dict[str, str]]:
        """Search by nutrient and get all food values for that nutrient"""
        attempt = 0
        while True:
            try:
                await self.page.goto(self.base_url, wait_until='domcontentloaded')
                
                # Wait for dropdown and select nutrient
                await self.page.wait_for_selector('#ddlNutrient', state='visible')
                await self.page.select_option('#ddlNutrient', label=nutrient_name)
                
                # Click search and wait for results
                await self.page.click('#btnSearch')
                await asyncio.sleep(1.2)
                
                # Find results table
                tables = await self.page.query_selector_all('table')
                results_table = None
                for table in tables:
                    rows = await table.query_selector_all('tr')
                    if len(rows) > 50:
                        results_table = table
                        break
                
                if not results_table:
                    return {}
                
                nutrient_data = {}
                rows = await results_table.query_selector_all('tr')
                
                for row in rows:
                    cells = await row.query_selector_all('td')
                    
                    if len(cells) < 7:
                        continue
                    
                    checkbox = await cells[0].query_selector('input[type="checkbox"]')
                    if not checkbox:
                        continue
                    
                    checkbox_id = await checkbox.get_attribute('id')
                    food_name = (await cells[1].inner_text()).strip()
                    if not food_name or '\n' in food_name:
                        continue
                    
                    # Extract food metadata for newly discovered foods
                    food_group = (await cells[2].inner_text()).strip()
                    food_sub_group = (await cells[3].inner_text()).strip()
                    serving_info = (await cells[4].inner_text()).strip()
                    
                    # Parse serving info
                    household_measure = serving_info
                    per_serving = ""
                    match = re.match(r'(.+?)\s*\(([^)]+)\)$', serving_info)
                    if match:
                        full_text = match.group(1).strip()
                        weight = match.group(2).strip()
                        household_measure = full_text  # Keeps any nested parentheses in measure
                        per_serving = weight  # Last parentheses is the weight
                    
                    nutrient_value = ""
                    nutrient_unit = ""
                    
                    for i in range(5, min(len(cells), 10)):
                        cell_text = (await cells[i].inner_text()).strip()
                        
                        if cell_text == nutrient_name:
                            continue
                        
                        if re.match(r'^[0-9]+\.?[0-9]*$', cell_text):
                            nutrient_value = cell_text
                            if i + 1 < len(cells):
                                next_text = (await cells[i + 1].inner_text()).strip()
                                if re.match(r'^[a-zA-Z%]+$', next_text):
                                    nutrient_unit = next_text
                            break
                    
                    if nutrient_value and food_name:
                        nutrient_data[food_name] = {
                            'unit': nutrient_unit,
                            'amount': nutrient_value,
                            'food_group': food_group,
                            'food_sub_group': food_sub_group,
                            'per_serving': per_serving,
                            'household_measure': household_measure,
                            'checkbox_id': checkbox_id
                        }
                
                return nutrient_data
            
            except Exception as e:
                attempt += 1
                print(f"  Retry {attempt} for {nutrient_name} (waiting 3s...)")
                await asyncio.sleep(3)
                continue
    
    def save_food_data(self, food_data: Dict[str, Any]):
        """
        Save a single food item to a JSON file
        
        File naming: <food_id>_<sanitized_food_name>.json
        Example: 110_Bacon_cooked_pan-fried.json
        """
        food_id = food_data['food_id']
        food_name = food_data['food_name']
        
        # Sanitize filename: remove special characters, replace spaces with underscores
        safe_name = re.sub(r'[^\w\s-]', '', food_name)  # Remove special chars
        safe_name = re.sub(r'\s+', '_', safe_name)  # Replace spaces with _
        filename = f"{food_id}_{safe_name[:50]}.json"  # Limit to 50 chars
        filepath = os.path.join(self.output_dir, filename)
        
        # IMPORTANT: Enforce consistent field order across ALL JSON files
        # This makes files easier to compare and read
        # Python dicts maintain insertion order (Python 3.7+)
        output = {
            'food_id': food_data.get('food_id', ''),
            'food_name': food_data.get('food_name', ''),
            'food_group': food_data.get('food_group', ''),
            'food_sub_group': food_data.get('food_sub_group', ''),
            'per_serving': food_data.get('per_serving', ''),
            'household_measure': food_data.get('household_measure', ''),
            'alternate_name': food_data.get('alternate_name', ''),
            'description': food_data.get('description', ''),
            'edible_portion': food_data.get('edible_portion', '100%'),
            'values_per_serving': food_data.get('values_per_serving', []),
            'nutrients': food_data.get('nutrients', []),
            'provider': 'sg_hpb'
        }
        
        # Write to file
        # indent=2: Pretty print with 2-space indentation
        # ensure_ascii=False: Preserve Unicode characters (e.g., Chinese names)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
    
    async def scrape_all(self, max_items: Optional[int] = None):
        """
        Main orchestrator function that runs the entire scraping process
        """
        print("Singapore HPB Food Composition Scraper")
        print("=" * 60)
        
        await self.setup_browser()
        
        try:
            # Step 1: Get all available nutrients from website
            self.all_nutrients = await self.get_all_nutrients_from_website()
            if not self.all_nutrients:
                print("Warning: No nutrients found, scraping will continue without nutrients")
            
            # Step 2: Get all food items from "All" filter
            foods = await self.get_all_food_items()
            
            if max_items:
                foods = foods[:max_items]
                print(f"Limited to {max_items} items for initial foods")
            
            # Create a dictionary to track all foods by name (for easy lookup)
            foods_dict = {food['food_name']: food for food in foods}
            initial_count = len(foods_dict)
            
            # Step 3: Get details for each food from initial list
            print(f"\nGetting details for {len(foods)} initial foods...")
            for i, food in enumerate(foods, 1):
                print(f"[{i}/{len(foods)}] {food['food_name']}")
                await self.get_food_details(food)
                food['nutrients'] = []  # Initialize nutrients array
                await asyncio.sleep(0.1)  # Small delay between foods
            
            # Step 4: Get ALL nutrients and discover new foods
            print(f"\nGetting all nutrients and discovering new foods...")
            newly_discovered_foods = []
            
            for i, nutrient_name in enumerate(self.all_nutrients, 1):
                print(f"  [{i}/{len(self.all_nutrients)}] {nutrient_name}")
                nutrient_data = await self.get_nutrient_data(nutrient_name)
                
                if nutrient_data:
                    for food_name, nutrient_info in nutrient_data.items():
                        # Check if this is a NEW food not in our initial list
                        if food_name not in foods_dict:
                            # Create new food entry (initialize all fields with defaults)
                            # Details will be populated later by get_food_details() in batch processing
                            new_food = {
                                'food_id': str(len(foods_dict) + 1),
                                'food_name': food_name,
                                'food_group': nutrient_info['food_group'],
                                'food_sub_group': nutrient_info['food_sub_group'],
                                'per_serving': nutrient_info['per_serving'],
                                'household_measure': nutrient_info['household_measure'],
                                'checkbox_id': nutrient_info['checkbox_id'],
                                'discovered_via_nutrient': nutrient_name,  # CRITICAL: Store which nutrient revealed this food
                                'alternate_name': '',  # Will be filled by get_food_details()
                                'description': '',  # Will be filled by get_food_details()
                                'edible_portion': '',  # Default, may be updated by get_food_details()
                                'values_per_serving': [],  # Will be filled by get_food_details()
                                'nutrients': []  # Will be populated as we iterate through nutrients
                            }
                            
                            print(f"    → New food discovered: {food_name}")
                            
                            # Add to dictionary and tracking list
                            foods_dict[food_name] = new_food
                            newly_discovered_foods.append(new_food)
                        
                        # Add nutrient to this food (whether existing or new)
                        foods_dict[food_name]['nutrients'].append({
                            'name': nutrient_name,
                            'unit': nutrient_info['unit'],
                            'amount': nutrient_info['amount']
                        })
                
                await asyncio.sleep(0.2)  # Small delay to avoid rate limiting
            
            # Step 4b: Get details for newly discovered foods (batch processing)
            # These foods don't appear in main "All" search, so we search by the nutrient that revealed them
            if newly_discovered_foods:
                print(f"\nGetting details for {len(newly_discovered_foods)} newly discovered foods...")
                for i, new_food in enumerate(newly_discovered_foods, 1):
                    print(f"  [{i}/{len(newly_discovered_foods)}] {new_food['food_name']} (via {new_food['discovered_via_nutrient']})")
                    await self.get_food_details_via_nutrient(new_food)  # Use special method for newly discovered foods
                    await asyncio.sleep(0.1)
            
            # Step 5: Save all foods (initial + newly discovered)
            all_foods = list(foods_dict.values())
            newly_discovered = len(all_foods) - initial_count
            
            print(f"\nSummary:")
            print(f"  Initial foods: {initial_count}")
            print(f"  Newly discovered: {newly_discovered}")
            print(f"  Total foods: {len(all_foods)}")
            
            print(f"\nSaving {len(all_foods)} foods...")
            for food in all_foods:
                self.save_food_data(food)
            
            print(f"\nDone! Saved to {self.output_dir}")
            avg_nutrients = sum(len(f.get('nutrients', [])) for f in all_foods) / len(all_foods) if all_foods else 0
            print(f"Average nutrients per food: {avg_nutrients:.1f}")
        
        finally:
            await self.close_browser()


async def main():
    scraper = SGHPBScraper()
    
    # Change max_items to None to scrape all ~109 foods
    # Keep it at 3 for testing to verify nutrients are extracted
    await scraper.scrape_all(max_items=None)


if __name__ == "__main__":
    asyncio.run(main())