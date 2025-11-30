"""
美团餐厅爬虫模块
支持根据地点名称搜索附近餐厅
"""
import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
import re


class MeituanSpider:
    """美团餐厅爬虫类"""
    
    def __init__(self, headless=True, wait_time=10):
        """
        初始化爬虫
        
        Args:
            headless: 是否使用无头模式
            wait_time: 等待时间（秒）
        """
        self.wait_time = wait_time
        self.driver = None
        self.setup_driver(headless)
    
    def setup_driver(self, headless=True):
        """设置Chrome浏览器驱动"""
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            # 尝试使用 webdriver-manager 自动管理 ChromeDriver
            try:
                from selenium.webdriver.chrome.service import Service
                from webdriver_manager.chrome import ChromeDriverManager
                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=options)
                print("✓ 使用 webdriver-manager 自动管理 ChromeDriver")
            except ImportError:
                # 如果没有安装 webdriver-manager，使用系统PATH中的ChromeDriver
                self.driver = webdriver.Chrome(options=options)
                print("✓ 使用系统PATH中的 ChromeDriver")
            
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        except Exception as e:
            print(f"浏览器驱动初始化失败: {e}")
            print("\n解决方案：")
            print("1. 安装 webdriver-manager（推荐）：pip install webdriver-manager")
            print("2. 或手动下载 ChromeDriver：https://chromedriver.chromium.org/")
            print("   详细说明请查看：ChromeDriver安装指南.md")
            raise
    
    def search_restaurants(self, location, max_pages=5):
        """
        搜索指定地点附近的餐厅
        
        Args:
            location: 地点名称（如：武汉大学）
            max_pages: 最大爬取页数
            
        Returns:
            餐厅信息列表
        """
        restaurants = []
        
        try:
            # 构建搜索URL
            search_url = f"https://www.meituan.com/search?q={location}&cate=1"
            print(f"正在访问: {search_url}")
            
            self.driver.get(search_url)
            time.sleep(3)  # 等待页面加载
            
            # 等待搜索结果加载
            try:
                WebDriverWait(self.driver, self.wait_time).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "poi-item"))
                )
            except TimeoutException:
                print("页面加载超时，尝试继续...")
            
            # 滚动页面加载更多内容
            self._scroll_page()
            
            # 解析当前页面的餐厅信息
            page_restaurants = self._parse_restaurants()
            restaurants.extend(page_restaurants)
            print(f"第1页: 找到 {len(page_restaurants)} 家餐厅")
            
            # 爬取多页
            for page in range(2, max_pages + 1):
                try:
                    # 查找并点击"下一页"按钮
                    next_button = self.driver.find_element(By.XPATH, "//a[contains(text(), '下一页') or contains(@class, 'next')]")
                    if next_button.is_enabled():
                        next_button.click()
                        time.sleep(3)
                        self._scroll_page()
                        
                        page_restaurants = self._parse_restaurants()
                        restaurants.extend(page_restaurants)
                        print(f"第{page}页: 找到 {len(page_restaurants)} 家餐厅")
                    else:
                        print("已到达最后一页")
                        break
                except NoSuchElementException:
                    print("未找到下一页按钮，可能已到达最后一页")
                    break
                except Exception as e:
                    print(f"翻页时出错: {e}")
                    break
                    
        except Exception as e:
            print(f"搜索过程中出错: {e}")
        
        return restaurants
    
    def _scroll_page(self):
        """滚动页面以加载更多内容"""
        for i in range(3):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
    
    def _parse_restaurants(self):
        """解析当前页面的餐厅信息"""
        restaurants = []
        
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            
            # 美团餐厅列表的选择器（需要根据实际页面结构调整）
            # 这里提供几种可能的选择器
            restaurant_items = soup.find_all('div', class_=re.compile(r'poi|restaurant|shop', re.I))
            
            if not restaurant_items:
                # 尝试其他选择器
                restaurant_items = soup.find_all('a', href=re.compile(r'/meishi/'))
            
            for item in restaurant_items:
                try:
                    restaurant_data = self._extract_restaurant_info(item)
                    if restaurant_data and restaurant_data.get('name'):
                        restaurants.append(restaurant_data)
                except Exception as e:
                    continue
            
        except Exception as e:
            print(f"解析页面时出错: {e}")
        
        return restaurants
    
    def _extract_restaurant_info(self, item):
        """从HTML元素中提取餐厅信息"""
        restaurant = {}
        
        try:
            # 餐厅名称
            name_elem = item.find(['a', 'div'], class_=re.compile(r'name|title', re.I))
            if not name_elem:
                name_elem = item.find('h3') or item.find('h4')
            restaurant['name'] = name_elem.get_text(strip=True) if name_elem else 'N/A'
            
            # 地址
            address_elem = item.find(['span', 'div'], class_=re.compile(r'address|location', re.I))
            if not address_elem:
                address_elem = item.find('p', class_=re.compile(r'address', re.I))
            restaurant['address'] = address_elem.get_text(strip=True) if address_elem else 'N/A'
            
            # 评分
            rating_elem = item.find(['span', 'div'], class_=re.compile(r'rating|score', re.I))
            if rating_elem:
                rating_text = rating_elem.get_text(strip=True)
                rating_match = re.search(r'(\d+\.?\d*)', rating_text)
                restaurant['rating'] = rating_match.group(1) if rating_match else 'N/A'
            else:
                restaurant['rating'] = 'N/A'
            
            # 人均消费
            price_elem = item.find(['span', 'div'], class_=re.compile(r'price|cost|avg', re.I))
            if price_elem:
                price_text = price_elem.get_text(strip=True)
                price_match = re.search(r'(\d+)', price_text)
                restaurant['avg_price'] = price_match.group(1) if price_match else 'N/A'
            else:
                restaurant['avg_price'] = 'N/A'
            
            # 评论数
            review_elem = item.find(['span', 'div'], class_=re.compile(r'review|comment', re.I))
            if review_elem:
                review_text = review_elem.get_text(strip=True)
                review_match = re.search(r'(\d+)', review_text)
                restaurant['review_count'] = review_match.group(1) if review_match else 'N/A'
            else:
                restaurant['review_count'] = 'N/A'
            
            # 链接
            link_elem = item.find('a', href=True)
            if link_elem:
                href = link_elem.get('href', '')
                if href.startswith('/'):
                    restaurant['url'] = f"https://www.meituan.com{href}"
                else:
                    restaurant['url'] = href
            else:
                restaurant['url'] = 'N/A'
            
            restaurant['source'] = '美团'
            
        except Exception as e:
            print(f"提取餐厅信息时出错: {e}")
        
        return restaurant
    
    def save_to_csv(self, restaurants, filename='meituan_restaurants.csv'):
        """保存餐厅信息到CSV文件"""
        if not restaurants:
            print("没有数据可保存")
            return
        
        headers = ['name', 'address', 'rating', 'avg_price', 'review_count', 'url', 'source']
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=headers)
                writer.writeheader()
                writer.writerows(restaurants)
            print(f"成功保存 {len(restaurants)} 家餐厅到 {filename}")
        except Exception as e:
            print(f"保存CSV文件时出错: {e}")
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()


def main():
    """主函数"""
    print("=== 美团餐厅爬虫 ===")
    
    location = input("请输入地点名称 (例如: 武汉大学): ").strip()
    if not location:
        print("地点不能为空！")
        return
    
    max_pages = input("请输入最大爬取页数 (默认3): ").strip()
    max_pages = int(max_pages) if max_pages.isdigit() else 3
    
    spider = MeituanSpider(headless=False)  # 设置为False以便调试
    
    try:
        restaurants = spider.search_restaurants(location, max_pages=max_pages)
        
        if restaurants:
            print(f"\n共找到 {len(restaurants)} 家餐厅")
            filename = f"{location}_美团餐厅.csv"
            spider.save_to_csv(restaurants, filename)
        else:
            print("未找到相关餐厅")
    finally:
        spider.close()


if __name__ == "__main__":
    main()

