#!/usr/bin/env python3
"""
Convert all individual JSON files to a single CSV file.
Arrays (values_per_serving, nutrients) are stored as JSON strings.
"""

import json
import pandas as pd
import os
import glob

def create_csv_row(data: dict) -> dict:
    """Create CSV row from food item data"""
    
    # Basic food information
    row = {
        'food_id': data.get('food_id', ''),
        'food_name': data.get('food_name', ''),
        'food_group': data.get('food_group', ''),
        'food_sub_group': data.get('food_sub_group', ''),
        'per_serving': data.get('per_serving', ''),
        'household_measure': data.get('household_measure', ''),
        'alternate_name': data.get('alternate_name', ''),
        'description': data.get('description', ''),
        'edible_portion': data.get('edible_portion', ''),
        'provider': data.get('provider', '')
    }
    
    # Convert arrays to JSON strings
    row['values_per_serving'] = json.dumps(data.get('values_per_serving', []), ensure_ascii=False)
    row['nutrients'] = json.dumps(data.get('nutrients', []), ensure_ascii=False)
    
    return row

def convert_all_json_to_csv():
    """Convert all JSON files to one comprehensive CSV"""
    
    datasets_dir = "datasets_sg_hpb"
    output_file = "datasets_sg_hpb/sg_hpb_combined.csv"
    
    print("Creating CSV from JSON files...")
    
    # Get all JSON files
    json_files = glob.glob(os.path.join(datasets_dir, "*.json"))
    json_files = [f for f in json_files if not f.endswith("sg_hpb_combined.json")]
    
    if not json_files:
        print("ERROR: No JSON files found!")
        return
    
    print(f"Found {len(json_files)} JSON files")
    
    # Process all files
    all_rows = []
    processed = 0
    
    for json_file in sorted(json_files):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            row = create_csv_row(data)
            all_rows.append(row)
            processed += 1
            
            if processed % 20 == 0:
                print(f"Processed {processed}/{len(json_files)} files...")
        
        except Exception as e:
            print(f"ERROR processing {os.path.basename(json_file)}: {e}")
    
    # Create DataFrame and sort by food_id
    df = pd.DataFrame(all_rows)
    df['food_id'] = df['food_id'].astype(int)
    df = df.sort_values('food_id').reset_index(drop=True)
    
    # Save CSV
    df.to_csv(output_file, index=False, encoding='utf-8')
    
    print(f"\n CSV created successfully!")
    print(f" Output: {output_file}")
    print(f" Rows: {len(df)}")
    print(f" Columns: {len(df.columns)}")
    print(f"\nColumn names:")
    for col in df.columns:
        print(f"  - {col}")
    
    print(f"\nUsage:")
    print(f"  import pandas as pd")
    print(f"  import json")
    print(f"  df = pd.read_csv('sg_hpb_combined.csv')")
    print(f"  # Parse JSON arrays:")
    print(f"  nutrients = json.loads(df.loc[0, 'nutrients'])")
    
    return output_file

def main():
    """Main function"""
    try:
        convert_all_json_to_csv()
        return 0
    except Exception as e:
        print(f"ERROR: {e}")
        return 1

if __name__ == "__main__":
    exit(main())

