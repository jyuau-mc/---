import os
import logging
import asyncio
from datetime import datetime
import pg8000  # 用于数据库连接 (纯Python驱动，Lambda兼容)

# 1. 配置日志
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# 2. 从环境变量获取数据库配置（请确保已在Lambda控制台中设置）
DB_CONFIG = {
    "host": os.environ['RDS_HOST'],
    "port": os.environ.get('RDS_PORT', '5432'),
    "database": os.environ['RDS_DATABASE'],
    "user": os.environ['RDS_USER'],
    "password": os.environ['RDS_PASSWORD']
}

def get_db_connection():
    """建立数据库连接"""
    try:
        # 注意：pg8000 使用 'database' 参数，而不是 'dbname'
        conn = pg8000.connect(
            host=os.environ['RDS_HOST'],
            port=int(os.environ.get('RDS_PORT', '5432')),
            user=os.environ['RDS_USER'],
            password=os.environ['RDS_PASSWORD'],
            database=os.environ['RDS_DATABASE']
        )
        logger.info("✅ 成功连接到数据库")
        return conn
    except Exception as e:
        logger.error(f"❌ 数据库连接失败: {e}")
        raise e

def save_weather_to_db(conn, weather_data):
    """将天气数据存入数据库"""
    insert_sql = """
    INSERT INTO weather_data (city, date, high_temp, low_temp, condition, crawled_time)
    VALUES (%s, %s, %s, %s, %s, %s);
    """
    try:
        with conn.cursor() as cur:
            for data in weather_data:
                cur.execute(insert_sql, (
                    data.get('city', 'Unknown'),
                    data.get('date', datetime.now().date()),
                    data.get('high_temp'),
                    data.get('low_temp'),
                    data.get('condition'),
                    datetime.now()
                ))
        conn.commit()
        logger.info(f"✅ 成功插入 {len(weather_data)} 条数据")
    except Exception as e:
        logger.error(f"❌ 数据插入失败: {e}")
        conn.rollback()
        raise e

async def crawl_with_browser(url):
    """
    使用无头浏览器爬取数据的核心函数
    注意：这是异步函数，必须在异步环境中调用
    """
    try:
        # 从pyppeteer导入launch（延迟导入避免Lambda初始化时报错）
        from pyppeteer import launch
        
        logger.info(f"🌐 正在启动浏览器，访问: {url}")
        
        # 关键配置：使用Lambda层提供的浏览器路径
        browser = await launch({
            'executablePath': '/opt/chromium',  # 指向层中的浏览器
            'headless': True,                   # 无头模式
            'args': [
                '--no-sandbox',                 # Lambda环境必须
                '--single-process',             # Lambda环境必须
                '--disable-dev-shm-usage',      # 防止内存问题
                '--disable-gpu',
                '--disable-setuid-sandbox',
                '--no-zygote',
                '--memory-pressure-off',
                '--disable-accelerated-2d-canvas',
                '--disable-software-rasterizer',
                '--disable-features=VizDisplayCompositor', # 禁用一些可视化特性
                '--disable-background-timer-throttling',
                '--disable-backgrounding-occluded-windows',
                '--disable-renderer-backgrounding',
                '--window-size=1280,1696',    # 设置一个明确的窗口大小
            ],
            'userDataDir': '/tmp/pyppeteer',  # ✅ 指定可写目录
        })
        
        page = await browser.newPage()
        
        # 设置浏览器参数（模拟普通用户）
        await page.setUserAgent('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        
        # 访问目标网址
        await page.goto(url, {'waitUntil': 'networkidle2', 'timeout': 60000})
        
        # 等待页面加载（可根据需要调整选择器）
        await page.waitForSelector('body', {'timeout': 30000})
        
        # --- 这里开始编写你的实际爬取逻辑 ---
        # 示例：获取页面标题
        page_title = await page.title()
        logger.info(f"📄 页面标题: {page_title}")
        
        # 示例：获取页面HTML（前1000字符用于调试）
        html_content = await page.content()
        logger.info(f"📋 页面内容预览: {html_content[:1000]}...")
        
        # 示例：提取特定元素
        # weather_elements = await page.querySelectorAll('.weather-class')
        # for elem in weather_elements:
        #     text = await page.evaluate('(element) => element.textContent', elem)
        #     logger.info(f"天气数据: {text}")
        
        # 为了演示，这里返回模拟数据
        # 你需要在这里替换为实际的数据提取逻辑
        extracted_data = [
            {'city': '北京', 'date': datetime.now().date(), 'high_temp': 18.5, 'low_temp': 8.0, 'condition': '晴'},
            {'city': '上海', 'date': datetime.now().date(), 'high_temp': 20.0, 'low_temp': 12.0, 'condition': '多云'}
        ]
        
        # --- 爬取逻辑结束 ---
        
        await browser.close()
        logger.info("✅ 浏览器已关闭")
        
        return extracted_data
        
    except Exception as e:
        logger.error(f"💥 浏览器爬取过程中出错: {e}")
        # 确保浏览器被关闭
        if 'browser' in locals() and browser:
            await browser.close()
        raise e

def lambda_handler(event, context):
    """
    Lambda主处理函数（注意：需要处理异步调用）
    """
    logger.info("🚀 天气爬虫Lambda函数开始执行")
    
    # 提取目标URL（可以从event参数获取）
    # 示例：如果通过API调用，event可能包含 {"url": "https://weather.com"}
    target_url = event.get('url', 'https://www.weather.com.cn/')  # 默认URL，请替换为实际天气网站
    
    try:
        # 在Lambda中运行异步函数的标准方式
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            data_list = loop.run_until_complete(crawl_with_browser(target_url))
        finally:
            loop.close()  # 务必关闭循环
        
        logger.info(f"📥 爬取到 {len(data_list)} 条数据")
        
        # 连接数据库并保存
        conn = get_db_connection()
        save_weather_to_db(conn, data_list)
        
        logger.info("🎉 Lambda函数执行成功！")
        return {
            'statusCode': 200,
            'body': f'成功爬取并存储 {len(data_list)} 条数据！'
        }
        
    except Exception as e:
        logger.error(f"💥 Lambda函数执行失败: {e}")
        return {
            'statusCode': 500,
            'body': f'处理过程中发生错误: {str(e)}'
        }