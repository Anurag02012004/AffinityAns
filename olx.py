import requests
from bs4 import BeautifulSoup
import json
import csv
import time
from datetime import datetime
import re

class OLXScraper:
    def __init__(self):
        self.base_url = "https://www.olx.in"
        self.search_url = "https://www.olx.in/items/q-car-cover"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
        # Add retry strategy
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
    def get_page_content(self, url, page=1):
        """Fetch page content with enhanced error handling"""
        try:
            if page > 1:
                url = f"{url}?page={page}"
            
            print(f"  Attempting to fetch: {url}")
            
            # Try with different timeout values
            timeouts = [30, 45, 60]  # Increased timeouts
            
            for timeout in timeouts:
                try:
                    response = self.session.get(url, timeout=timeout)
                    response.raise_for_status()
                    print(f"  ✓ Successfully fetched with timeout {timeout}s")
                    return response.text
                except requests.exceptions.ReadTimeout:
                    print(f"  ⚠ Timeout with {timeout}s, trying next...")
                    continue
                except requests.exceptions.ConnectionError as e:
                    print(f"  ⚠ Connection error: {e}")
                    time.sleep(5)  # Wait before retry
                    continue
            
            # If all timeouts fail, try with a simple request
            print("  Trying with basic request...")
            response = requests.get(url, headers={'User-Agent': self.headers['User-Agent']}, timeout=60)
            response.raise_for_status()
            return response.text
            
        except Exception as e:
            print(f"  ✗ All attempts failed: {e}")
            return None
    
    def extract_listing_data(self, listing_element):
        """Extract data from a single listing element"""
        try:
            data = {}
            
            # Title
            title_elem = listing_element.find('span', {'data-aut-id': 'itemTitle'})
            data['title'] = title_elem.text.strip() if title_elem else 'N/A'
            
            # Price
            price_elem = listing_element.find('span', {'data-aut-id': 'itemPrice'})
            data['price'] = price_elem.text.strip() if price_elem else 'N/A'
            
            # Location
            location_elem = listing_element.find('span', {'data-aut-id': 'item-location'})
            data['location'] = location_elem.text.strip() if location_elem else 'N/A'
            
            # Date
            date_elem = listing_element.find('span', {'data-aut-id': 'itemDate'})
            data['date'] = date_elem.text.strip() if date_elem else 'N/A'
            
            # Link
            link_elem = listing_element.find('a', href=True)
            if link_elem and link_elem['href'].startswith('/'):
                data['link'] = self.base_url + link_elem['href']
            elif link_elem and link_elem['href'].startswith('http'):
                data['link'] = link_elem['href']
            else:
                data['link'] = 'N/A'
            
            # Image URL
            img_elem = listing_element.find('img')
            data['image_url'] = img_elem.get('src', 'N/A') if img_elem else 'N/A'
            
            # Description (if available)
            desc_elem = listing_element.find('span', class_='_2tW1I')
            data['description'] = desc_elem.text.strip() if desc_elem else 'N/A'
            
            return data
            
        except Exception as e:
            print(f"Error extracting listing data: {e}")
            return None
    
    def scrape_listings(self, max_pages=5):
        """Scrape listings from multiple pages"""
        all_listings = []
        
        print(f"Starting to scrape car cover listings from OLX...")
        print(f"URL: {self.search_url}")
        
        for page in range(1, max_pages + 1):
            print(f"Scraping page {page}...")
            
            html_content = self.get_page_content(self.search_url, page)
            if not html_content:
                print(f"Failed to fetch page {page}")
                continue
            
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Find listing containers - OLX uses different selectors
            listings = soup.find_all('div', {'data-aut-id': 'itemBox'}) or \
                      soup.find_all('div', class_='_1ONrY') or \
                      soup.find_all('li', {'data-aut-id': 'itemBox'})
            
            if not listings:
                print(f"No listings found on page {page}")
                break
            
            page_listings = []
            for listing in listings:
                listing_data = self.extract_listing_data(listing)
                if listing_data and listing_data['title'] != 'N/A':
                    page_listings.append(listing_data)
            
            all_listings.extend(page_listings)
            print(f"Found {len(page_listings)} listings on page {page}")
            
            # Be respectful to the server
            time.sleep(2)
            
            # If no listings found, probably reached the end
            if not page_listings:
                break
        
        return all_listings
    
    def save_to_json(self, data, filename="olx_car_covers.json"):
        """Save data to JSON file"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'search_query': 'car cover',
                    'search_url': self.search_url,
                    'scrape_time': datetime.now().isoformat(),
                    'total_results': len(data),
                    'listings': data
                }, f, indent=2, ensure_ascii=False)
            print(f"Data saved to {filename}")
        except Exception as e:
            print(f"Error saving JSON file: {e}")
    
    def save_to_csv(self, data, filename="olx_car_covers.csv"):
        """Save data to CSV file"""
        try:
            if not data:
                print("No data to save to CSV")
                return
            
            fieldnames = ['title', 'price', 'location', 'date', 'link', 'image_url', 'description']
            
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(data)
            print(f"Data saved to {filename}")
        except Exception as e:
            print(f"Error saving CSV file: {e}")
    
    def save_to_txt(self, data, filename="olx_car_covers.txt"):
        """Save data to text file"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"OLX Car Cover Search Results\n")
                f.write(f"Search URL: {self.search_url}\n")
                f.write(f"Scrape Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Total Results: {len(data)}\n")
                f.write("="*80 + "\n\n")
                
                for i, listing in enumerate(data, 1):
                    f.write(f"LISTING {i}\n")
                    f.write("-" * 40 + "\n")
                    f.write(f"Title: {listing['title']}\n")
                    f.write(f"Price: {listing['price']}\n")
                    f.write(f"Location: {listing['location']}\n")
                    f.write(f"Date: {listing['date']}\n")
                    f.write(f"Link: {listing['link']}\n")
                    if listing['description'] != 'N/A':
                        f.write(f"Description: {listing['description']}\n")
                    f.write("\n")
            
            print(f"Data saved to {filename}")
        except Exception as e:
            print(f"Error saving text file: {e}")

def main():
    """Main function to run the scraper"""
    print("="*60)
    print("OLX Car Cover Scraper - Enhanced Version")
    print("="*60)
    
    scraper = OLXScraper()
    
    # Test connection first
    print("\n🔄 Testing connection to OLX...")
    test_content = scraper.get_page_content(scraper.search_url)
    if not test_content:
        print("\n❌ Cannot connect to OLX. Possible solutions:")
        print("1. Check your internet connection")
        print("2. Try using a VPN (OLX might block certain regions)")
        print("3. OLX might be experiencing technical issues")
        print("4. Try running the script at a different time")
        print("\n💡 Alternative approach - Manual method:")
        print("   1. Go to https://www.olx.in/items/q-car-cover")
        print("   2. Save the page as HTML")
        print("   3. Modify script to read from local file")
        return
    else:
        print("✅ Connection successful!")
    
    # Scrape listings (reduced pages to avoid being blocked)
    listings = scraper.scrape_listings(max_pages=2)  # Reduced from 3 to 2
    
    if not listings:
        print("\n❌ No listings found. Troubleshooting:")
        print("1. OLX structure might have changed")
        print("2. Anti-bot protection is active")
        print("3. Search query returned no results")
        
        # Try alternative search
        print("\n🔄 Trying alternative approach...")
        alternative_scraper = OLXScraper()
        alternative_scraper.search_url = "https://www.olx.in/items/q-car+cover"  # Different query format
        alternative_listings = alternative_scraper.scrape_listings(max_pages=1)
        
        if alternative_listings:
            listings = alternative_listings
            print("✅ Alternative search successful!")
        else:
            print("❌ Alternative search also failed")
            return
    
    print(f"\n📊 Total listings found: {len(listings)}")
    
    if listings:
        # Save to multiple formats
        scraper.save_to_json(listings)
        scraper.save_to_csv(listings)
        scraper.save_to_txt(listings)
        
        print(f"\n📁 Files created:")
        print(f"   • olx_car_covers.json - {len(listings)} records")
        print(f"   • olx_car_covers.csv  - Spreadsheet format")  
        print(f"   • olx_car_covers.txt  - Human readable")
        
        print(f"\n🔍 Sample listings:")
        for i, listing in enumerate(listings[:3]):  # Show first 3
            print(f"\n{i+1}. {listing['title'][:60]}...")
            print(f"   💰 Price: {listing['price']}")
            print(f"   📍 Location: {listing['location']}")
            print(f"   🔗 Link: {listing['link'][:50]}...")
    else:
        print("\n❌ No data was extracted")
        
    print(f"\n✨ Scraping completed!")

if __name__ == "__main__":
    main()