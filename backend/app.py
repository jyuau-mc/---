from flask import Flask, render_template, request, jsonify
import json
from datetime import datetime, timedelta
from weather_crawler import WeatherCrawler
import random

app = Flask(__name__)
crawler = WeatherCrawler()

# 默认城市
DEFAULT_CITIES = ['北京', '上海', '广州', '深圳', '杭州', '南京', '成都', '武汉']

@app.route('/')
def index():
    """首页"""
    city_list = crawler.get_city_list()
    return render_template('index.html', 
                         default_cities=DEFAULT_CITIES,
                         all_cities=city_list)

@app.route('/api/weather/realtime')
def get_realtime_weather():
    """获取实时天气API"""
    city_name = request.args.get('city', '北京')
    
    # 获取实时天气数据
    weather_data = crawler.get_real_time_weather(city_name)
    
    if weather_data:
        result = {
            'success': True,
            'city': city_name,
            'data': weather_data,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
    else:
        # 如果爬虫失败，使用模拟数据
        result = {
            'success': True,
            'city': city_name,
            'data': {
                '城市': city_name,
                '实时温度': f"{random.randint(15, 30)}℃",
                '天气状况': random.choice(['晴', '多云', '阴', '小雨']),
                '风向': random.choice(['东风', '南风', '西风', '北风']),
                '风力': random.choice(['微风', '3-4级', '4-5级']),
                '湿度': f"{random.randint(40, 90)}%",
                '空气质量': random.choice(['优', '良', '轻度污染']),
                '更新时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            },
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
    
    return jsonify(result)

@app.route('/api/weather/forecast')
def get_7day_forecast():
    """获取7天天气预报API"""
    city_name = request.args.get('city', '北京')
    
    # 获取7天天气预报
    forecast_data = crawler.get_7day_forecast(city_name)
    
    if forecast_data:
        result = {
            'success': True,
            'city': city_name,
            'data': forecast_data
        }
    else:
        # 使用模拟数据
        result = {
            'success': True,
            'city': city_name,
            'data': crawler.get_mock_7day_forecast(city_name)
        }
    
    return jsonify(result)

@app.route('/api/weather/hourly')
def get_hourly_forecast():
    """获取逐小时天气预报API"""
    city_name = request.args.get('city', '北京')
    
    # 获取逐小时天气预报
    hourly_data = crawler.get_hourly_forecast(city_name)
    
    if hourly_data:
        result = {
            'success': True,
            'city': city_name,
            'data': hourly_data
        }
    else:
        # 使用模拟数据
        result = {
            'success': True,
            'city': city_name,
            'data': crawler.get_mock_hourly_forecast()
        }
    
    return jsonify(result)

@app.route('/api/weather/historical')
def get_historical_weather():
    """获取历史天气数据API"""
    city_name = request.args.get('city', '北京')
    days = int(request.args.get('days', 30))
    
    # 获取历史天气数据
    historical_data = crawler.get_historical_weather(city_name, days)
    
    # 提取温度数据用于图表
    dates = [item['日期'] for item in historical_data]
    max_temps = [item['最高温度'] for item in historical_data]
    min_temps = [item['最低温度'] for item in historical_data]
    avg_temps = [item['平均温度'] for item in historical_data]
    aqi_data = [item['空气质量指数'] for item in historical_data]
    
    result = {
        'success': True,
        'city': city_name,
        'days': days,
        'dates': dates,
        'max_temps': max_temps,
        'min_temps': min_temps,
        'avg_temps': avg_temps,
        'aqi_data': aqi_data,
        'historical_data': historical_data[-30:]  # 返回最近30天数据用于表格展示
    }
    
    return jsonify(result)

@app.route('/api/cities')
def get_city_list():
    """获取城市列表API"""
    cities = crawler.get_city_list()
    return jsonify({
        'success': True,
        'cities': cities
    })

@app.route('/api/weather/compare')
def compare_cities_weather():
    """比较多个城市天气API"""
    cities_param = request.args.get('cities', '北京,上海')
    cities = [city.strip() for city in cities_param.split(',') if city.strip()]
    
    if len(cities) > 5:  # 限制最多比较5个城市
        cities = cities[:5]
    
    comparison_data = []
    
    for city in cities:
        # 获取实时天气
        weather_data = crawler.get_real_time_weather(city)
        if not weather_data:
            weather_data = {
                '城市': city,
                '实时温度': f"{random.randint(15, 30)}℃",
                '天气状况': random.choice(['晴', '多云', '阴', '小雨']),
                '风向': random.choice(['东风', '南风', '西风', '北风']),
                '风力': random.choice(['微风', '3-4级', '4-5级']),
                '湿度': f"{random.randint(40, 90)}%"
            }
        
        comparison_data.append(weather_data)
    
    return jsonify({
        'success': True,
        'cities': cities,
        'data': comparison_data
    })

if __name__ == '__main__':
    print("启动天气数据爬虫图表系统...")
    print("访问地址: http://127.0.0.1:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)