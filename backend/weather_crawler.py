# 在文件开头，添加必要的导入
import psycopg2
from psycopg2 import sql
import os
#原有的其他导入
import requests
from bs4 import BeautifulSoup
import json
import time
import re
from datetime import datetime, timedelta
import pandas as pd

# ============= 1. 配置数据库连接参数（★务必替换成自己的DB信息★） =============
DB_CONFIG = {
    "host": "weather-db.cb7tkhcneyut.us-east-1.rds.amazonaws.com",  # 你的RDS终端节点
    "port": 5432,
    "database": "postgres",      # 你创建的数据库名，初始通常是 postgres
    "user": "postgres",          # 你的主用户名
    "password": os.environ.get("RDS_PASSWORD"),  # ★ 重要：从环境变量读取密码
    # "password": "你的密码",    # ❌ 不安全！绝对不要直接写在这里
}

# ============= 2. 定义数据库连接和操作函数 =============
def connect_to_rds():
    """建立与RDS PostgreSQL的连接"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        print("✅ 成功连接到RDS PostgreSQL数据库")
        return conn
    except Exception as e:
        print(f"❌ 连接数据库失败: {e}")
        return None

def create_weather_table(conn):
    """创建存储天气数据的表（如果不存在）"""
    # ★ 根据你的天气数据字段设计表结构，以下为示例
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS weather_data (
        id SERIAL PRIMARY KEY,
        city VARCHAR(100) NOT NULL,
        date DATE NOT NULL,
        high_temp DECIMAL(5,2),
        low_temp DECIMAL(5,2),
        condition VARCHAR(50),
        humidity INTEGER,
        crawled_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """
    try:
        with conn.cursor() as cur:
            cur.execute(create_table_sql)
            conn.commit()
            print("✅ 数据表 'weather_data' 准备就绪")
    except Exception as e:
        print(f"❌ 创建表失败: {e}")
        conn.rollback()


def insert_weather_data(conn, data_list):
    """将天气数据列表插入数据库"""
    # ★ 注意：这里的字段和占位符数量必须与你的数据匹配
    insert_sql = """
    INSERT INTO weather_data (city, date, high_temp, low_temp, condition, humidity)
    VALUES (%s, %s, %s, %s, %s, %s);
    """
    try:
        with conn.cursor() as cur:
            for data in data_list:
                # ★ 确保这里的键名与你抓取的字典键名完全一致
                cur.execute(insert_sql, (
                    data['city'],
                    data['date'],
                    data['high_temp'],
                    data['low_temp'],
                    data['condition'],
                    data['humidity']
                ))
            conn.commit()
            print(f"✅ 成功插入 {len(data_list)} 条天气数据")
    except Exception as e:
        print(f"❌ 插入数据失败: {e}")
        conn.rollback()

def transform_and_save_data(conn, historical_data_list):
    """
    将 get_historical_weather 返回的数据转换为数据库表格式并保存
    """
    transformed_list = []
    for item in historical_data_list:
        # 1. 转换字段名和提取数值
        # 注意：`item['天气']` 对应数据库的 `condition` 字段
        # `item['最高温度']` 是数字，需要转换成浮点数
        transformed_item = {
            'city': '北京',  # 这里可以根据需要改成参数传入
            'date': item['日期'],
            'high_temp': float(item['最高温度']), # 转换为浮点数
            'low_temp': float(item['最低温度']),
            'condition': item['天气'],
            'humidity': 60  # ★ 注意：历史天气模拟数据里没有湿度，这里给个默认值，比如60
            # 或者从其他途径获取，暂时用默认值保证表结构一致
        }
        transformed_list.append(transformed_item)
    
    # 2. 调用之前写好的插入函数
    insert_weather_data(conn, transformed_list)



class WeatherCrawler:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2',
            'Connection': 'keep-alive',
        }
        
        # 中国主要城市编码（中国天气网）
        self.city_codes = {
            '北京': '101010100',
            '上海': '101020100',
            '广州': '101280101',
            '深圳': '101280601',
            '杭州': '101210101',
            '南京': '101190101',
            '武汉': '101200101',
            '成都': '101270101',
            '重庆': '101040100',
            '西安': '101110101',
            '天津': '101030100',
            '沈阳': '101070101',
            '哈尔滨': '101050101',
            '郑州': '101180101',
            '长沙': '101250101',
            '福州': '101230101',
            '厦门': '101230201',
            '青岛': '101120201',
            '大连': '101070201',
            '苏州': '101190401',
            '合肥': '101220101',
            '南昌': '101240101',
            '昆明': '101290101',
            '南宁': '101300101',
            '贵阳': '101260101',
            '兰州': '101160101',
            '西宁': '101150101',
            '银川': '101170101',
            '乌鲁木齐': '101130101',
            '拉萨': '101140101'
        }
    
    def get_city_code(self, city_name):
        """获取城市编码"""
        # 先尝试从已知编码中查找
        if city_name in self.city_codes:
            return self.city_codes[city_name]
        
        # 如果不在已知列表中，尝试通过搜索获取
        try:
            search_url = f"http://toy1.weather.com.cn/search?cityname={city_name}"
            response = requests.get(search_url, headers=self.headers, timeout=5)
            response.encoding = 'utf-8'
            
            if response.status_code == 200 and response.text:
                # 解析返回的JSON数据
                data = response.text
                # 格式如: "101010100|北京|北京|beijing|bj"
                matches = re.findall(r'"(\d+)\|([^|]+)\|', data)
                if matches:
                    return matches[0][0]  # 返回第一个匹配的城市编码
        except Exception as e:
            print(f"搜索城市编码时出错: {e}")
        
        # 默认返回北京的编码
        return '101010100'
    
    def get_real_time_weather(self, city_name='北京'):
        """获取实时天气信息"""
        try:
            city_code = self.get_city_code(city_name)
            url = f"http://www.weather.com.cn/weather/{city_code}.shtml"
            
            response = requests.get(url, headers=self.headers, timeout=10)
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 获取实时天气信息
                weather_data = {}
                
                # 获取城市名称
                city_element = soup.select('.crumbs.fl a')
                if city_element and len(city_element) >= 3:
                    weather_data['城市'] = city_element[2].text.strip()
                else:
                    weather_data['城市'] = city_name
                
                # 获取实时温度
                temp_element = soup.select('.tem span')
                if temp_element:
                    weather_data['实时温度'] = temp_element[0].text.strip() + '℃'
                
                # 获取天气状况
                wea_element = soup.select('.wea')
                if wea_element:
                    weather_data['天气状况'] = wea_element[0].text.strip()
                
                # 获取湿度、风向、风力等信息
                win_element = soup.select('.win span')
                if win_element and len(win_element) >= 2:
                    weather_data['风向'] = win_element[0].get('title', '').strip()
                    weather_data['风力'] = win_element[1].text.strip()
                
                # 获取湿度
                humidity_element = soup.select('li.hum')
                if humidity_element:
                    weather_data['湿度'] = humidity_element[0].text.replace('湿度', '').strip()
                
                # 获取空气质量
                air_element = soup.select('li.air a')
                if air_element:
                    weather_data['空气质量'] = air_element[0].text.strip()
                
                # 获取日出日落时间
                sun_element = soup.select('li.sun')
                if sun_element and len(sun_element) >= 2:
                    weather_data['日出'] = sun_element[0].text.replace('日出', '').strip()
                    weather_data['日落'] = sun_element[1].text.replace('日落', '').strip()
                
                # 获取更新时间
                update_element = soup.select('.time')
                if update_element:
                    weather_data['更新时间'] = update_element[0].text.strip()
                else:
                    weather_data['更新时间'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                return weather_data
            return None
        except Exception as e:
            print(f"获取实时天气时出错: {e}")
            return None
    
    def get_7day_forecast(self, city_name='北京'):
        """获取7天天气预报"""
        try:
            city_code = self.get_city_code(city_name)
            url = f"http://www.weather.com.cn/weather/{city_code}.shtml"
            
            response = requests.get(url, headers=self.headers, timeout=10)
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 获取7天天气预报
                forecast_data = []
                days = soup.select('.t.clearfix li')
                
                for i, day in enumerate(days[:7]):  # 只取前7天
                    day_data = {}
                    
                    # 获取日期
                    date_element = day.select('h1')
                    if date_element:
                        day_data['日期'] = date_element[0].text.strip()
                    
                    # 获取天气状况
                    wea_element = day.select('.wea')
                    if wea_element:
                        day_data['天气'] = wea_element[0].text.strip()
                    
                    # 获取温度
                    temp_element = day.select('.tem')
                    if temp_element:
                        temp_text = temp_element[0].text.strip()
                        # 提取最高温度和最低温度
                        if '~' in temp_text:
                            temps = temp_text.split('~')
                            day_data['最高温度'] = temps[0].strip()
                            day_data['最低温度'] = temps[1].strip()
                        else:
                            day_data['温度'] = temp_text
                    
                    # 获取风向风力
                    win_element = day.select('.win span')
                    if win_element:
                        if len(win_element) >= 1:
                            day_data['风向'] = win_element[0].get('title', '').strip()
                        if len(win_element) >= 2:
                            day_data['风力'] = win_element[1].text.strip()
                    
                    forecast_data.append(day_data)
                
                return forecast_data
            return None
        except Exception as e:
            print(f"获取7天预报时出错: {e}")
            return self.get_mock_7day_forecast(city_name)
    
    def get_mock_7day_forecast(self, city_name='北京'):
        """模拟7天天气预报数据（当爬虫失败时使用）"""
        forecast_data = []
        today = datetime.now()
        
        weather_types = ['晴', '多云', '阴', '小雨', '中雨', '阵雨', '雷阵雨']
        
        for i in range(7):
            date = (today + timedelta(days=i)).strftime('%m月%d日')
            if i == 0:
                date = '今天'
            elif i == 1:
                date = '明天'
            elif i == 2:
                date = '后天'
            
            weather = weather_types[i % len(weather_types)]
            max_temp = 25 + i % 5
            min_temp = 15 + i % 5
            
            forecast_data.append({
                '日期': date,
                '天气': weather,
                '最高温度': f"{max_temp}℃",
                '最低温度': f"{min_temp}℃",
                '风向': ['东风', '南风', '西风', '北风'][i % 4],
                '风力': ['微风', '3-4级', '4-5级'][i % 3]
            })
        
        return forecast_data
    
    def get_hourly_forecast(self, city_name='北京'):
        """获取逐小时天气预报"""
        try:
            city_code = self.get_city_code(city_name)
            url = f"http://www.weather.com.cn/weather/{city_code}.shtml"
            
            response = requests.get(url, headers=self.headers, timeout=10)
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 获取逐小时天气预报
                hourly_data = []
                
                # 中国天气网的逐小时预报通常在script标签中
                scripts = soup.find_all('script')
                for script in scripts:
                    if script.string and 'hour3data' in script.string:
                        # 提取小时数据
                        match = re.search(r'hour3data=(\[.*?\])', script.string)
                        if match:
                            hour_json = match.group(1)
                            try:
                                hours = json.loads(hour_json)
                                for hour in hours[:24]:  # 只取前24小时
                                    if len(hour) >= 3:
                                        hourly_data.append({
                                            '时间': hour[0],
                                            '温度': hour[1] + '℃',
                                            '天气': hour[2]
                                        })
                            except:
                                pass
                
                # 如果没有找到小时数据，返回模拟数据
                if not hourly_data:
                    return self.get_mock_hourly_forecast()
                
                return hourly_data[:12]  # 只返回12小时数据
            return None
        except Exception as e:
            print(f"获取逐小时预报时出错: {e}")
            return self.get_mock_hourly_forecast()
    
    def get_mock_hourly_forecast(self):
        """模拟逐小时天气预报数据"""
        hourly_data = []
        current_hour = datetime.now().hour
        
        for i in range(12):
            hour = (current_hour + i) % 24
            time_str = f"{hour:02d}:00"
            temp = 20 + (i % 6) - 3
            weather = ['晴', '多云', '阴'][i % 3]
            
            hourly_data.append({
                '时间': time_str,
                '温度': f"{temp}℃",
                '天气': weather
            })
        
        return hourly_data
    
    def get_city_list(self):
        """获取支持的城市列表"""
        return list(self.city_codes.keys())
    
    def get_historical_weather(self, city_name='北京', days=30):
        """获取历史天气数据（模拟数据，实际需要调用历史天气接口）"""
        historical_data = []
        today = datetime.now()
        
        weather_types = ['晴', '多云', '阴', '小雨', '中雨', '阵雨']
        
        for i in range(days, 0, -1):
            date = (today - timedelta(days=i)).strftime('%Y-%m-%d')
            weather = weather_types[i % len(weather_types)]
            max_temp = 20 + (i % 10)
            min_temp = 10 + (i % 8)
            aqi = 50 + (i % 50)  # 空气质量指数
            
            historical_data.append({
                '日期': date,
                '天气': weather,
                '最高温度': max_temp,
                '最低温度': min_temp,
                '平均温度': (max_temp + min_temp) / 2,
                '空气质量指数': aqi
            })
        
        return historical_data

# 测试爬虫
if __name__ == '__main__':
    crawler = WeatherCrawler()
    print("测试天气爬虫...")
    
    # 测试实时天气
    realtime = crawler.get_real_time_weather('北京')
    if realtime:
        print(f"北京实时天气: {realtime}")
    
    # 测试7天预报
    forecast = crawler.get_7day_forecast('北京')
    if forecast:
        print(f"北京7天预报: 共{len(forecast)}天")
        for day in forecast:
            print(f"  {day['日期']}: {day['天气']}, {day.get('最高温度', 'N/A')}/{day.get('最低温度', 'N/A')}")
    
    # 测试逐小时预报
    hourly = crawler.get_hourly_forecast('北京')
    if hourly:
        print(f"北京逐小时预报: 共{len(hourly)}小时")
        for hour in hourly[:6]:  # 只显示前6小时
            print(f"  {hour['时间']}: {hour['温度']}, {hour['天气']}")
    
    # 测试城市列表
    cities = crawler.get_city_list()
    print(f"支持的城市: {', '.join(cities[:10])}...")

    # ============= 新增：测试历史天气并存入数据库 =============
    print("\n开始爬取并存储历史天气数据...")
    
    # 1. 先设置环境变量（如果还没设置）
    if not os.environ.get("RDS_PASSWORD"):
        print("❌ 请先设置环境变量 RDS_PASSWORD")
        print("   在终端执行: export RDS_PASSWORD='你的密码'")
        # 这里可以直接退出，或尝试其他不依赖数据库的测试
        # sys.exit(1)
    else:
        # 2. 获取历史天气数据（模拟数据，用于测试）
        historical_data = crawler.get_historical_weather('北京', days=7) # 先爬7天测试
        print(f"获取到 {len(historical_data)} 条历史天气数据")

        # 3. 连接数据库
        conn = connect_to_rds()
        if conn:
            # 4. 创建表
            create_weather_table(conn)
            # 5. 插入数据（注意：需要转换数据格式）
            # 调用下面新增的 `transform_and_save_data` 函数
            transform_and_save_data(conn, historical_data)
            conn.close()
            print("🎉 历史天气数据入库流程完成！")