import requests
import csv
import time
import os

def get_location_coords(address, api_key):
    """
    Converts an address to coordinates using Amap Geocoding API.
    """
    url = 'https://restapi.amap.com/v3/geocode/geo'
    params = {
        'key': api_key,
        'address': address
    }
    try:
        response = requests.get(url, params=params)
        data = response.json()
        if data['status'] == '1' and data['count'] != '0':
            location = data['geocodes'][0]['location']
            return location
        else:
            print(f"Error getting location: {data.get('info', 'Unknown error')}")
            return None
    except Exception as e:
        print(f"Request failed: {e}")
        return None

def search_pois(location, api_key, keywords='美食', radius=1000):
    """
    Searches for POIs around a location using Amap Place API.
    """
    url = 'https://restapi.amap.com/v3/place/around'
    all_pois = []
    page = 1
    
    while True:
        print(f"Fetching page {page}...")
        params = {
            'key': api_key,
            'location': location,
            'keywords': keywords,
            'radius': radius,
            'offset': 20,
            'page': page,
            'extensions': 'all'
        }
        
        try:
            response = requests.get(url, params=params)
            data = response.json()
            
            if data['status'] == '1':
                pois = data['pois']
                if not pois:
                    break
                
                for poi in pois:
                    # Extract relevant fields
                    poi_data = {
                        'name': poi.get('name'),
                        'type': poi.get('type'),
                        'address': poi.get('address'),
                        'tel': poi.get('tel'),
                        'rating': poi.get('biz_ext', {}).get('rating', 'N/A'),
                        'cost': poi.get('biz_ext', {}).get('cost', 'N/A'),
                        'location': poi.get('location')
                    }
                    all_pois.append(poi_data)
                
                # Check if we've reached the limit or end of results
                if len(pois) < 20:
                    break
                page += 1
                time.sleep(0.5) # Be nice to the API
            else:
                print(f"API Error: {data.get('info')}")
                break
                
        except Exception as e:
            print(f"Request failed: {e}")
            break
            
    return all_pois

def save_to_csv(pois, filename='restaurants.csv'):
    """
    Saves the list of POIs to a CSV file.
    """
    if not pois:
        print("No data to save.")
        return

    headers = ['name', 'type', 'address', 'tel', 'rating', 'cost', 'location']
    
    try:
        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(pois)
        print(f"Successfully saved {len(pois)} restaurants to {filename}")
    except Exception as e:
        print(f"Error saving CSV: {e}")

def main():
    print("=== 高德地图周边美食爬取脚本 ===")
    
    # 1. Get API Key
    api_key = input("请输入您的高德地图 Web服务 API Key: ").strip()
    if not api_key:
        print("API Key 不能为空！")
        return

    # 2. Get Location
    address = input("请输入中心地点名称 (例如: 武汉大学): ").strip()
    if not address:
        print("地点不能为空！")
        return
        
    # 3. Get Search Radius
    radius_input = input("请输入搜索半径 (米, 默认1000): ").strip()
    radius = int(radius_input) if radius_input.isdigit() else 1000

    print(f"\n正在获取 '{address}' 的经纬度...")
    location_coords = get_location_coords(address, api_key)
    
    if location_coords:
        print(f"坐标: {location_coords}")
        print(f"开始搜索周边 {radius} 米范围内的美食...")
        
        restaurants = search_pois(location_coords, api_key, radius=radius)
        
        if restaurants:
            print(f"共找到 {len(restaurants)} 家餐厅。")
            save_to_csv(restaurants, f"{address}_美食.csv")
        else:
            print("未找到相关餐厅。")
    else:
        print("无法获取该地点的坐标，请检查地点名称是否正确。")

if __name__ == "__main__":
    main()
