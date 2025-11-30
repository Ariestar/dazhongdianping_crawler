# dianping_crawler.py - 大众点评餐饮店爬虫脚本 (Edge 修正版)

import random
import time
import os
import csv
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import requests

# ====================================================================
# 1. 配置信息
# ====================================================================

# CSV 文件保存路径
CSV_FILE_PATH = "武汉大学_美食.csv"

# 爬虫的起始 URL 模板
# 搜索"武汉大学"附近的美食餐厅
# 16 是武汉的城市代码，10 是美食分类，%E6%AD%A6%E6%B1%89%E5%A4%A7%E5%AD%A6 是"武汉大学"的URL编码
# 搜索页面的分页格式通常是 p{pageNo} 参数
START_URL_TEMPLATE = "https://www.dianping.com/search/keyword/16/10_%E6%AD%A6%E6%B1%89%E5%A4%A7%E5%AD%A6/p{pageNo}" 

# ====================================================================
# 2. CSV 文件操作函数
# ====================================================================

# CSV 文件的列名
CSV_HEADERS = ['id', 'name', 'detail_url', 'avatar_url', 'star', 'reviews', 
               'price', 'region', 'category', 'score', 'longitude', 'latitude']

# 用于存储已爬取的 ID（避免重复）
crawled_ids = set()

def load_existing_ids():
    """从 CSV 文件加载已存在的餐厅 ID"""
    if not os.path.exists(CSV_FILE_PATH):
        return set()
    
    existing_ids = set()
    try:
        with open(CSV_FILE_PATH, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if 'id' in row and row['id']:
                    existing_ids.add(row['id'])
        print(f"📂 从 CSV 文件加载了 {len(existing_ids)} 个已存在的餐厅 ID")
    except Exception as e:
        print(f"⚠️ 加载 CSV 文件失败: {e}")
    
    return existing_ids

def exist(id):
    """检查餐厅ID是否已存在（从 CSV 文件或内存集合中）"""
    # 如果内存集合为空，先加载 CSV 文件
    if not crawled_ids:
        existing_ids = load_existing_ids()
        crawled_ids.update(existing_ids)
    
    return id in crawled_ids

def update_restaurant_data(restaurant):
    """保存餐厅数据到 CSV 文件"""
    # 检查是否已存在
    restaurant_id = restaurant.get('id')
    if not restaurant_id:
        print("⚠️ 餐厅 ID 为空，跳过保存")
        return
    
    # 如果已存在，跳过
    if exist(restaurant_id):
        print(f"⏭️ ID {restaurant_id} 已存在，跳过保存")
        return
    
    # 准备数据行
    row_data = {
        'id': restaurant_id,
        'name': restaurant.get('name', ''),
        'detail_url': restaurant.get('detail_url', ''),
        'avatar_url': restaurant.get('avatar_url', ''),
        'star': restaurant.get('star', ''),
        'reviews': restaurant.get('reviews', ''),
        'price': restaurant.get('price', ''),
        'region': restaurant.get('region', ''),
        'category': restaurant.get('category', ''),
        'score': restaurant.get('score', ''),
        'longitude': restaurant.get('longitude', ''),
        'latitude': restaurant.get('latitude', '')
    }
    
    # 写入 CSV 文件
    file_exists = os.path.exists(CSV_FILE_PATH)
    
    try:
        with open(CSV_FILE_PATH, 'a', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
            
            # 如果文件不存在，写入表头
            if not file_exists:
                writer.writeheader()
            
            # 写入数据行
            writer.writerow(row_data)
        
        # 添加到内存集合
        crawled_ids.add(restaurant_id)
        print(f"✅ 数据保存成功：{restaurant.get('name', 'N/A')}")
        
    except Exception as e:
        print(f"❌ CSV 文件写入失败: {e}")

# ====================================================================
# 3. 核心爬取逻辑
# ====================================================================

def check_page_status(driver):
    """检查页面状态，判断是否遇到 403 或其他错误"""
    try:
        page_title = driver.title.lower()
        page_source_preview = driver.page_source[:2000].lower()
        current_url = driver.current_url
        
        # 检查 403
        if "403" in page_title or "forbidden" in page_source_preview or "403" in current_url:
            return "403"
        
        # 检查验证码
        if "验证" in page_title or "验证码" in page_source_preview or "安全验证" in page_source_preview:
            return "verify"
        
        # 检查登录
        if "登录" in page_title or "login" in page_source_preview:
            return "login"
        
        return "ok"
    except:
        return "unknown"

def crawl_data(driver, url):
    """访问列表页并爬取详情"""
    # 保存列表页 URL，用于返回
    list_page_url = url
    
    try:
        # 设置 Referer，让请求看起来是从上一页跳转过来的
        try:
            # 如果是第一页，Referer 设为首页；否则设为上一页
            if "p1" in url or url.endswith("/p1") or (url.count("p") == 1 and "p1" in url):
                referer_url = "https://www.dianping.com/"
            else:
                # 上一页的URL
                page_match = re.search(r'p(\d+)', url)
                if page_match:
                    current_page = int(page_match.group(1))
                    if current_page > 1:
                        prev_page = current_page - 1
                        referer_url = url.replace(f"p{current_page}", f"p{prev_page}")
                    else:
                        referer_url = "https://www.dianping.com/"
                else:
                    referer_url = "https://www.dianping.com/"
            
            driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
                "headers": {
                    "Referer": referer_url,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7"
                }
            })
        except:
            pass  # 如果设置失败，继续执行
        
        driver.get(url)
        print(f"🌐 正在访问: {url}")
        
        # 检查是否遇到 403
        time.sleep(2)  # 先等待一下，让页面开始加载
        page_title = driver.title
        if "403" in page_title or "Forbidden" in page_title:
            print("❌ 遇到 403 Forbidden，可能需要等待或更换策略")
            return
        
        # 等待页面加载，使用显式等待
        try:
            # 等待列表容器加载
            wait = WebDriverWait(driver, 20)
            wait.until(EC.presence_of_element_located((By.ID, 'shop-all-list')))
            print("✅ 页面列表容器加载完成")
        except TimeoutException:
            print("⚠️ 页面加载超时，尝试继续...")
            # 检查是否是 403
            if "403" in driver.title or "forbidden" in driver.page_source[:1000].lower():
                print("❌ 确认遇到 403 Forbidden")
                return
        
        # 随机等待，模拟人类行为（增加等待时间）
        second = random.randint(5, 10) 
        print(f"⏳ 等待 {second} 秒加载页面...")
        time.sleep(second)
        
        # 滚动页面，触发懒加载
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
        time.sleep(2)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)

        # 获取列表元素，使用多种方式尝试
        ul_element = None
        try:
            ul_element = driver.find_element(By.ID, 'shop-all-list').find_element(By.TAG_NAME, 'ul')
        except NoSuchElementException:
            # 尝试其他选择器
            try:
                ul_element = driver.find_element(By.CSS_SELECTOR, '#shop-all-list ul')
            except:
                print(f"❌ 错误：无法找到餐饮列表容器，可能遇到了验证码或页面结构变更。")
                print(f"当前页面标题: {driver.title}")
                return
        
        if not ul_element:
            print(f"❌ 错误：没有获取到餐饮列表容器")
            return
            
        lis = ul_element.find_elements(By.TAG_NAME, 'li')
        
        if not lis:
            print("⚠️ 未找到任何店铺列表项，可能页面结构已变化")
            return

    except Exception as e:
        print(f"❌ 错误：访问列表页失败: {e}")
        return

    print(f"📊 当前页面发现 {len(lis)} 家店铺")

    for li in lis:
        restaurant = {}
        
        try:
            # 1. 获取 ID
            element = li.find_element(By.CSS_SELECTOR, 'div[class="pic"]').find_element(By.TAG_NAME, 'a')
            restaurant['id'] = element.get_attribute('data-shopid')
            
            if not restaurant['id']: continue

            # 2. 查重
            if exist(restaurant['id']):
                print(f"⏭️ ID {restaurant['id']} 已存在，跳过。")
                continue
            
            detail_url = f"https://www.dianping.com/shop/{restaurant['id']}"
            restaurant['detail_url'] = detail_url
            
            print(f"🔍 正在爬取: {restaurant['id']} ...")
            
            # 3. 打开详情页（增强反爬虫措施）
            # 先设置正确的 Referer（从列表页跳转）
            try:
                driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
                    "headers": {
                        "Referer": list_page_url,  # 使用列表页 URL 作为 Referer
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                        "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7"
                    }
                })
            except:
                pass
            
            # 使用 driver.get() 直接访问，而不是新窗口（更稳定）
            driver.get(detail_url)
            
            # 等待页面开始加载
            time.sleep(random.randint(2, 4))
            
            # 检查是否遇到 403
            page_title = driver.title
            page_source_preview = driver.page_source[:1000].lower()
            if "403" in page_title or "forbidden" in page_source_preview:
                print(f"❌ 详情页遇到 403 Forbidden: {detail_url}")
                print("⏳ 等待 10 秒后重试...")
                time.sleep(10)
                
                # 重新访问列表页，重新建立会话
                try:
                    driver.get(list_page_url)
                    time.sleep(5)
                    print("✅ 已返回列表页，跳过当前餐厅")
                    continue  # 跳过当前餐厅，继续下一个
                except:
                    pass
                continue
            
            # 等待详情页加载
            try:
                wait = WebDriverWait(driver, 20)
                wait.until(EC.presence_of_element_located((By.ID, 'pc-shop-head')))
                print("✅ 详情页加载完成")
            except TimeoutException:
                # 再次检查是否是 403
                if "403" in driver.title or "forbidden" in driver.page_source[:1000].lower():
                    print(f"❌ 详情页确认遇到 403 Forbidden: {detail_url}")
                    # 返回列表页
                    try:
                        driver.get(list_page_url)
                        time.sleep(5)
                        print("✅ 已返回列表页，跳过当前餐厅")
                    except:
                        pass
                    continue
                print(f"⚠️ 详情页加载超时: {detail_url}")
                raise
            
            # 增加等待时间，模拟人类浏览行为
            wait_time = random.randint(5, 10)
            print(f"⏳ 等待 {wait_time} 秒，模拟浏览行为...")
            time.sleep(wait_time)
            
            # 模拟滚动页面
            driver.execute_script("window.scrollTo(0, 300);")
            time.sleep(1)
            driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)

            # 4. 解析详情页，添加异常处理
            try:
                head = driver.find_element(By.ID, 'pc-shop-head')
                left = head.find_element(By.CLASS_NAME, 'leftPanel')
                right = head.find_element(By.CLASS_NAME, 'rightPanel')
                iconPanelPc = left.find_element(By.CLASS_NAME, 'iconPanelPc') 
                bottomPanel = left.find_element(By.CLASS_NAME, 'bottomPanel') 
                middlePanel = left.find_element(By.CLASS_NAME, 'middlePanel')
            except NoSuchElementException as e:
                print(f"⚠️ 详情页元素定位失败: {e}")
                raise 
            
            # 5. 下载图片（带反爬处理）
            try:
                img_element = right.find_element(By.TAG_NAME, 'img')
                img_url = img_element.get_attribute('src')
                restaurant['avatar_url'] = img_url if img_url else ''
                
                # --- 核心修改：使用 Selenium 的 Cookie 下载图片 ---
                if img_url:
                    try:
                        cookies = {c['name']: c['value'] for c in driver.get_cookies()}
                        headers = {'User-Agent': driver.execute_script("return navigator.userAgent")}
                        res = requests.get(img_url, headers=headers, cookies=cookies, timeout=10)
                        if res.status_code == 200:
                            # 这里可以添加保存 res.content 到本地的代码
                            pass
                    except Exception as e:
                        print(f"⚠️ 图片下载失败: {e}")
            except NoSuchElementException:
                restaurant['avatar_url'] = ''
                print("⚠️ 未找到图片元素")
            # -----------------------------------------------

            # 6. 获取文本信息，添加异常处理
            try:
                restaurant['name'] = left.find_element(By.CLASS_NAME, 'shopName').text
            except:
                restaurant['name'] = ''
                
            try:
                restaurant['star'] = iconPanelPc.find_element(By.CLASS_NAME, 'star-score').text
            except:
                restaurant['star'] = ''
                
            try:
                restaurant['reviews'] = iconPanelPc.find_element(By.CLASS_NAME, 'reviews').text
            except:
                restaurant['reviews'] = ''
                
            try:
                restaurant['price'] = iconPanelPc.find_element(By.CLASS_NAME, 'price').text
            except:
                restaurant['price'] = ''
                
            try:
                restaurant['region'] = bottomPanel.find_element(By.CLASS_NAME, 'region').text
            except:
                restaurant['region'] = ''
                
            try:
                restaurant['category'] = bottomPanel.find_element(By.CLASS_NAME, 'category').text
            except:
                restaurant['category'] = ''
                
            try:
                restaurant['score'] = middlePanel.find_element(By.CLASS_NAME, 'scoreText').text
            except:
                restaurant['score'] = ''
            
            try:
                desc_left = left.find_element(By.ID, 'shop-map').find_element(By.CLASS_NAME, 'desc-left')
                restaurant['longitude'] = desc_left.get_attribute('data-launch-lng') or ''
                restaurant['latitude'] = desc_left.get_attribute('data-launch-lat') or ''
            except:
                restaurant['longitude'] = ''
                restaurant['latitude'] = ''
            
            # 7. 入库
            update_restaurant_data(restaurant)

        except Exception as e:
            print(f"⚠️ 单条爬取失败: {e}")
            # 如果出错，尝试返回列表页
            try:
                if "shop" in driver.current_url:
                    driver.get(list_page_url)
                    time.sleep(3)
            except:
                pass
        finally:
            # 返回列表页（使用 driver.get 而不是窗口切换）
            try:
                # 如果当前在详情页，返回列表页
                if "shop" in driver.current_url and "/shop/" in driver.current_url:
                    driver.get(list_page_url)
                    time.sleep(random.randint(3, 6))  # 增加等待时间，避免频繁请求
            except Exception as e:
                print(f"⚠️ 返回列表页失败: {e}")

# ====================================================================
# 4. 主程序 (带反爬配置)
# ====================================================================

def main():
    # --- 1. 配置反爬虫伪装 (解决 403 Forbidden) ---
    edge_options = Options()
    
    # 禁用自动化标志（关键）
    edge_options.add_argument('--disable-blink-features=AutomationControlled') 
    edge_options.add_experimental_option('excludeSwitches', ['enable-automation', 'enable-logging'])
    edge_options.add_experimental_option('useAutomationExtension', False)
    
    # 伪装 User-Agent（使用最新的 Edge 版本）
    edge_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0')
    
    # 添加更多反爬虫配置
    edge_options.add_argument('--disable-gpu')
    edge_options.add_argument('--no-sandbox')
    edge_options.add_argument('--disable-dev-shm-usage')
    edge_options.add_argument('--disable-extensions')
    edge_options.add_argument('--disable-infobars')
    edge_options.add_argument('--start-maximized')  # 最大化窗口，更接近真实用户
    
    # 关键：禁用自动化检测相关
    edge_options.add_argument('--disable-blink-features=AutomationControlled')
    edge_options.add_argument('--disable-features=IsolateOrigins,site-per-process')
    
    # 添加语言和地区设置
    edge_options.add_argument('--lang=zh-CN')
    edge_options.add_experimental_option('prefs', {
        'intl.accept_languages': 'zh-CN,zh,en-US,en'
    })
    
    # 禁用日志，减少特征
    edge_options.add_experimental_option('excludeSwitches', ['enable-logging', 'enable-automation'])

    try:
        # 获取当前脚本所在目录的路径
        current_directory = os.path.dirname(os.path.abspath(__file__))
        # 拼接驱动文件的完整路径
        driver_path = os.path.join(current_directory, 'msedgedriver.exe')
        
        # 检查驱动文件是否存在
        if os.path.exists(driver_path):
            print(f"✅ 找到 Edge 驱动: {driver_path}")
            service = Service(executable_path=driver_path)
            driver = webdriver.Edge(service=service, options=edge_options)
        else:
            print(f"⚠️ 未找到本地驱动文件，尝试使用系统 PATH 中的驱动")
            print(f"提示：如果失败，请将 msedgedriver.exe 放在脚本目录: {current_directory}")
            driver = webdriver.Edge(options=edge_options)
        
        # 注入 JS 彻底隐藏 webdriver 属性和其他自动化特征
        stealth_js = """
        // 隐藏 webdriver 属性
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
        
        // 伪造 plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5]
        });
        
        // 伪造 languages
        Object.defineProperty(navigator, 'languages', {
            get: () => ['zh-CN', 'zh', 'en-US', 'en']
        });
        
        // 伪造 platform
        Object.defineProperty(navigator, 'platform', {
            get: () => 'Win32'
        });
        
        // 伪造 hardwareConcurrency
        Object.defineProperty(navigator, 'hardwareConcurrency', {
            get: () => 8
        });
        
        // 伪造 deviceMemory
        Object.defineProperty(navigator, 'deviceMemory', {
            get: () => 8
        });
        
        // 覆盖 Chrome 对象
        window.chrome = {
            runtime: {}
        };
        
        // 伪造 permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );
        
        // 伪造 Notification
        Object.defineProperty(window, 'Notification', {
            get: () => ({
                permission: 'default'
            })
        });
        """
        
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": stealth_js
        })
        
        # 设置额外的 CDP 命令来隐藏自动化特征
        driver.execute_cdp_cmd("Network.setUserAgentOverride", {
            "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
            "acceptLanguage": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7"
        })
        
        print("✅ 浏览器启动成功（已开启强化反爬虫模式）")
    except Exception as e:
        print(f"❌ 浏览器启动失败: {e}")
        print("提示：请检查 msedgedriver.exe 是否存在且版本匹配。")
        print("解决方案：")
        print("1. 确保 msedgedriver.exe 在脚本目录下")
        print("2. 或确保 Edge 驱动在系统 PATH 中")
        print("3. 检查 Edge 浏览器和驱动版本是否匹配")
        return

    # --- 2. 先访问首页并完成登录（重要：避免 403 和卡顿） ---
    try:
        print("\n" + "="*60)
        print("🔐 步骤 1: 访问首页并完成登录")
        print("="*60)
        
        # 先访问首页，建立正常的浏览器会话
        homepage_url = "https://www.dianping.com"
        print(f"🌐 正在访问首页: {homepage_url}")
        driver.get(homepage_url)
        
        # 模拟人类行为：随机等待
        wait_time = random.randint(3, 6)
        print(f"⏳ 等待 {wait_time} 秒，模拟真实用户行为...")
        time.sleep(wait_time)
        
        # 模拟鼠标移动和滚动
        driver.execute_script("window.scrollTo(0, 300);")
        time.sleep(1)
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)
        
        print("✅ 首页加载完成")
        
        # 检查是否需要登录
        page_source_preview = driver.page_source[:2000].lower()
        current_url = driver.current_url
        
        # 如果当前在登录页或需要登录，引导用户登录
        if "login" in current_url.lower() or "登录" in driver.title or "登录" in page_source_preview:
            print("\n" + "="*60)
            print("🔑 【检测到需要登录】")
            print("="*60)
            print("请在浏览器中完成登录：")
            print("1. 使用手机扫码登录（推荐）")
            print("2. 或使用账号密码登录")
            print("3. 完成任何验证码或滑块验证")
            print("4. 确保登录成功后，页面显示正常")
            print("="*60 + "\n")
        else:
            # 检查是否已经登录（通过检查页面元素）
            try:
                # 尝试查找登录相关的元素，如果找不到可能已经登录
                login_elements = driver.find_elements(By.XPATH, "//a[contains(text(), '登录')]")
                if login_elements:
                    print("\n" + "="*60)
                    print("🔑 【建议先登录】")
                    print("="*60)
                    print("为了确保爬取顺利，建议先完成登录：")
                    print("1. 点击页面右上角的【登录】按钮")
                    print("2. 使用手机扫码或账号密码登录")
                    print("3. 完成任何验证码或滑块验证")
                    print("4. 确保登录成功后，页面显示正常")
                    print("="*60 + "\n")
            except:
                pass
        
        # 等待用户完成登录
        print("⏳ 等待您完成登录...")
        input(">> 登录完成后，请按回车键继续...")
        
        # 验证登录状态（可选）
        print("✅ 继续下一步...")
        time.sleep(2)
        
    except Exception as e:
        print(f"⚠️ 访问首页时出错: {e}，继续尝试...")
    
    # --- 3. 登录完成后，访问目标页面 ---
    try:
        target_url = START_URL_TEMPLATE.format(pageNo=1)
        print(f"\n" + "="*60)
        print(f"🔐 步骤 2: 访问目标页面（已登录状态）")
        print("="*60)
        print(f"🌐 正在打开目标页面: {target_url}")
        
        # 设置 Referer，让请求看起来是从首页跳转过来的
        try:
            driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
                "headers": {
                    "Referer": "https://www.dianping.com/",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1"
                }
            })
        except:
            pass
        
        driver.get(target_url)
        
        # 等待页面初始加载
        wait_time = random.randint(5, 8)
        print(f"⏳ 等待 {wait_time} 秒加载页面...")
        time.sleep(wait_time)
        
        # 检查页面状态
        current_url = driver.current_url
        page_title = driver.title
        print(f"📍 当前 URL: {current_url}")
        print(f"📄 页面标题: {page_title}")
        
        # 检查是否遇到 403 或需要验证
        page_source_preview = driver.page_source[:3000].lower()
        is_403 = "403" in page_title or "forbidden" in page_source_preview or "403" in driver.page_source[:500]
        is_verify = "验证" in page_title or "验证码" in page_source_preview or "安全验证" in page_source_preview
        is_login_required = "登录" in page_title or "login" in current_url.lower()
        
        if is_403:
            print("\n" + "="*60)
            print("❌ 【检测到 403 Forbidden 错误】")
            print("="*60)
            print("可能的原因：")
            print("1. IP 被限制")
            print("2. 请求频率过高")
            print("3. 浏览器特征被识别")
            print("\n解决方案：")
            print("1. 等待 10-30 分钟后重试")
            print("2. 更换网络/IP")
            print("3. 手动在浏览器中访问并完成验证")
            print("="*60 + "\n")
            input(">> 如果已手动处理，请按回车继续，否则请按 Ctrl+C 退出...")
        elif is_login_required:
            print("\n" + "="*60)
            print("🔑 【检测到需要登录】")
            print("="*60)
            print("页面跳转到了登录页，请完成登录：")
            print("1. 使用手机扫码登录（推荐）")
            print("2. 或使用账号密码登录")
            print("3. 完成任何验证码或滑块验证")
            print("4. 登录成功后，页面会自动跳转或手动访问目标页面")
            print("="*60 + "\n")
            input(">> 登录完成后，请按回车键继续...")
        elif is_verify:
            print("\n" + "="*60)
            print("🛑 【检测到需要验证】 🛑")
            print("="*60)
            print("1. 浏览器已打开。请手动完成【滑块验证】或其他验证。")
            print("2. 确保页面已显示正常的【餐饮店列表】。")
            print("3. 完成后，请在下方按【回车键】继续...")
            print("="*60 + "\n")
            
            input(">> 按回车键继续运行...")
            print("🚀 验证通过，开始爬取...")
        else:
            # 检查是否成功加载了列表页
            try:
                driver.find_element(By.ID, 'shop-all-list')
                print("✅ 页面加载正常，餐饮店列表已显示，开始爬取...")
            except:
                print("⚠️ 未检测到餐饮店列表，但继续尝试爬取...")
        
        # --- 3. 循环翻页 ---
        START_PAGE = 6  # 起始页码（从第几页开始爬取）
        pageTotal = 50  # 默认爬取到第 50 页
        success_count = 0
        fail_count = 0
        
        print(f"\n{'='*60}")
        print(f"📋 爬取配置：从第 {START_PAGE} 页开始，到第 {pageTotal} 页结束")
        print(f"{'='*60}\n")
        
        # 从 START_PAGE 开始爬取
        for i in range(START_PAGE - 1, pageTotal):
            pageNo = i + 1
            url = START_URL_TEMPLATE.format(pageNo=pageNo)
            print(f"\n{'='*60}")
            print(f"📄 正在爬取第 {pageNo}/{pageTotal} 页（从第 {START_PAGE} 页开始）")
            print(f"{'='*60}")
            
            try:
                # 检查当前页面状态
                status = check_page_status(driver)
                if status == "403":
                    print(f"\n❌ 检测到 403 Forbidden，等待 30 秒后重试...")
                    time.sleep(30)
                    # 重新访问首页建立会话
                    try:
                        driver.get("https://www.dianping.com")
                        time.sleep(5)
                        print("✅ 已重新建立会话")
                    except:
                        pass
                
                crawl_data(driver, url)
                success_count += 1
                fail_count = 0  # 成功后重置失败计数
                
                # 每爬取3页，休息一下，避免被反爬（降低频率）
                if pageNo % 3 == 0:
                    rest_time = random.randint(15, 30)
                    print(f"\n⏸️ 已爬取 {pageNo} 页，休息 {rest_time} 秒，避免触发反爬虫...")
                    time.sleep(rest_time)
            except Exception as e:
                fail_count += 1
                print(f"❌ 第 {pageNo} 页爬取失败: {e}")
                
                # 如果连续失败2次，等待更长时间
                if fail_count >= 2:
                    wait_time = random.randint(20, 40)
                    print(f"\n⚠️ 连续失败 {fail_count} 次，等待 {wait_time} 秒后继续...")
                    time.sleep(wait_time)
                    
                    # 如果连续失败3次，可能需要重新验证
                    if fail_count >= 3:
                        print("\n⚠️ 连续失败次数过多，可能需要重新验证或检查网络")
                        print("建议：")
                        print("1. 检查浏览器是否正常显示页面")
                        print("2. 检查是否需要重新登录")
                        print("3. 等待更长时间后重试")
                        user_input = input("按回车继续，或输入 'q' 退出: ")
                        if user_input.lower() == 'q':
                            break
                        fail_count = 0
            
            # 页面间随机等待（增加等待时间，避免触发 403）
            wait_between_pages = random.randint(8, 15)
            print(f"⏸️ 页面间等待 {wait_between_pages} 秒，避免触发反爬虫...")
            time.sleep(wait_between_pages)
        
        print(f"\n✅ 爬取完成！成功: {success_count} 页，失败: {fail_count} 页")
            
    except KeyboardInterrupt:
        print("\n用户停止脚本。")
    except Exception as e:
        print(f"发生未预期的错误: {e}")
    finally:
        print("程序结束。")
        # driver.quit() # 调试期间建议注释，以便查看浏览器最后状态

if __name__ == "__main__":
    main()