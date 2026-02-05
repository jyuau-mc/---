// 全局变量
let currentCity = '北京';
let temperatureChart = null;
let aqiChart = null;
let comparisonChart = null;

// 设置城市
function setCity(city) {
    $('#cityInput').val(city);
    loadWeatherData();
}

// 加载天气数据
function loadWeatherData() {
    currentCity = $('#cityInput').val() || '北京';
    
    // 显示加载状态
    $('#realtimeInfo').html('<div class="loading"><i class="fas fa-spinner fa-spin"></i> 加载中...</div>');
    $('#forecastTable tbody').html('<tr><td colspan="4"><div class="loading"><i class="fas fa-spinner fa-spin"></i> 加载中...</div></td></tr>');
    
    // 获取实时天气
    $.getJSON(`/api/weather/realtime?city=${currentCity}`, function(data) {
        if (data.success) {
            updateRealtimeInfo(data.data);
        }
    });
    
    // 获取7天预报
    $.getJSON(`/api/weather/forecast?city=${currentCity}`, function(data) {
        if (data.success) {
            updateForecastTable(data.data);
        }
    });
    
    // 获取历史数据并绘制图表
    loadHistoricalWeather();
}

// 更新实时天气信息
function updateRealtimeInfo(weatherData) {
    let html = '';
    
    if (weatherData['城市']) {
        html += `<div class="weather-item">
                    <span class="weather-label">城市:</span>
                    <span class="weather-value">${weatherData['城市']}</span>
                </div>`;
    }
    
    if (weatherData['实时温度']) {
        html += `<div class="weather-item">
                    <span class="weather-label">当前温度:</span>
                    <span class="weather-value">${weatherData['实时温度']}</span>
                </div>`;
    }
    
    if (weatherData['天气状况']) {
        html += `<div class="weather-item">
                    <span class="weather-label">天气状况:</span>
                    <span class="weather-value">${weatherData['天气状况']}</span>
                </div>`;
    }
    
    if (weatherData['风向'] && weatherData['风力']) {
        html += `<div class="weather-item">
                    <span class="weather-label">风向风力:</span>
                    <span class="weather-value">${weatherData['风向']} ${weatherData['风力']}</span>
                </div>`;
    }
    
    if (weatherData['湿度']) {
        html += `<div class="weather-item">
                    <span class="weather-label">湿度:</span>
                    <span class="weather-value">${weatherData['湿度']}</span>
                </div>`;
    }
    
    if (weatherData['空气质量']) {
        html += `<div class="weather-item">
                    <span class="weather-label">空气质量:</span>
                    <span class="weather-value">${weatherData['空气质量']}</span>
                </div>`;
    }
    
    if (weatherData['更新时间']) {
        html += `<div class="weather-item">
                    <span class="weather-label">更新时间:</span>
                    <span class="weather-value">${weatherData['更新时间']}</span>
                </div>`;
    }
    
    $('#realtimeInfo').html(html);
}

// 更新7天预报表格
function updateForecastTable(forecastData) {
    let tbody = $('#forecastTable tbody');
    tbody.empty();
    
    forecastData.forEach(day => {
        let temp = day['最高温度'] ? `${day['最高温度']}/${day['最低温度']}` : day['温度'] || 'N/A';
        let row = `<tr>
            <td>${day['日期']}</td>
            <td>${day['天气'] || 'N/A'}</td>
            <td>${temp}</td>
            <td>${day['风向'] || 'N/A'} ${day['风力'] || ''}</td>
        </tr>`;
        tbody.append(row);
    });
}

// 加载历史天气数据并绘制图表
function loadHistoricalWeather() {
    $.getJSON(`/api/weather/historical?city=${currentCity}&days=30`, function(data) {
        if (data.success) {
            drawTemperatureChart(data);
            drawAQIChart(data);
        }
    });
}

// 绘制温度趋势图
function drawTemperatureChart(data) {
    const chartDom = document.getElementById('temperatureChart');
    if (!chartDom) return;
    
    if (temperatureChart) {
        temperatureChart.dispose();
    }
    
    temperatureChart = echarts.init(chartDom);
    
    const option = {
        title: {
            text: `${data.city} 近${data.days}天温度趋势`,
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'normal'
            }
        },
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                let result = params[0].name + '<br/>';
                params.forEach(param => {
                    result += `${param.seriesName}: ${param.value}℃<br/>`;
                });
                return result;
            }
        },
        legend: {
            data: ['最高温度', '最低温度', '平均温度'],
            top: 30
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            top: 80,
            containLabel: true
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: data.dates.map(date => date.substring(5)), // 只显示月-日
            axisLabel: {
                rotate: 45
            }
        },
        yAxis: {
            type: 'value',
            name: '温度(℃)',
            axisLabel: {
                formatter: '{value} °C'
            }
        },
        series: [
            {
                name: '最高温度',
                type: 'line',
                data: data.max_temps,
                itemStyle: {
                    color: '#ff6384'
                },
                smooth: true
            },
            {
                name: '最低温度',
                type: 'line',
                data: data.min_temps,
                itemStyle: {
                    color: '#36a2eb'
                },
                smooth: true
            },
            {
                name: '平均温度',
                type: 'line',
                data: data.avg_temps,
                itemStyle: {
                    color: '#4bc0c0'
                },
                smooth: true
            }
        ]
    };
    
    temperatureChart.setOption(option);
    
    // 响应窗口大小变化
    window.addEventListener('resize', function() {
        temperatureChart.resize();
    });
}

// 绘制空气质量指数图表
function drawAQIChart(data) {
    const chartDom = document.getElementById('aqiChart');
    if (!chartDom) return;
    
    if (aqiChart) {
        aqiChart.dispose();
    }
    
    aqiChart = echarts.init(chartDom);
    
    // 根据AQI值确定颜色
    const aqiColors = data.aqi_data.map(aqi => {
        if (aqi <= 50) return '#00e400';      // 优
        else if (aqi <= 100) return '#ffff00'; // 良
        else if (aqi <= 150) return '#ff7e00'; // 轻度污染
        else if (aqi <= 200) return '#ff0000'; // 中度污染
        else if (aqi <= 300) return '#99004c'; // 重度污染
        else return '#7e0023';                // 严重污染
    });
    
    const option = {
        title: {
            text: `${data.city} 近${data.days}天空气质量指数`,
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'normal'
            }
        },
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                return params[0].name + '<br/>AQI: ' + params[0].value;
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            top: 80,
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: data.dates.map(date => date.substring(5)),
            axisLabel: {
                rotate: 45
            }
        },
        yAxis: {
            type: 'value',
            name: 'AQI'
        },
        series: [{
            name: 'AQI',
            type: 'bar',
            data: data.aqi_data,
            itemStyle: {
                color: function(params) {
                    return aqiColors[params.dataIndex];
                }
            },
            markLine: {
                data: [
                    {type: 'average', name: '平均值'},
                    {yAxis: 50, name: '优'},
                    {yAxis: 100, name: '良'},
                    {yAxis: 150, name: '轻度污染'}
                ],
                label: {
                    formatter: '{b}: {c}'
                }
            }
        }]
    };
    
    aqiChart.setOption(option);
    
    window.addEventListener('resize', function() {
        aqiChart.resize();
    });
}

// 加载逐小时预报
function loadHourlyForecast() {
    $.getJSON(`/api/weather/hourly?city=${currentCity}`, function(data) {
        if (data.success) {
            showHourlyForecast(data.data);
        }
    });
}

// 显示逐小时预报
function showHourlyForecast(hourlyData) {
    let html = '<h3>逐小时天气预报</h3><div class="hourly-container">';
    
    hourlyData.forEach(hour => {
        html += `<div class="hour-item">
            <div class="hour-time">${hour['时间']}</div>
            <div class="hour-temp">${hour['温度']}</div>
            <div class="hour-weather">${hour['天气']}</div>
        </div>`;
    });
    
    html += '</div>';
    
    // 使用弹窗或更新某个区域显示
    $('#realtimeInfo').html(html);
    
    // 添加样式
    $('<style>')
        .prop('type', 'text/css')
        .html(`
            .hourly-container {
                display: flex;
                overflow-x: auto;
                padding: 10px 0;
            }
            .hour-item {
                flex: 0 0 auto;
                width: 80px;
                text-align: center;
                padding: 10px;
                border-right: 1px solid #eee;
            }
            .hour-item:last-child {
                border-right: none;
            }
            .hour-time {
                font-weight: bold;
                margin-bottom: 5px;
            }
            .hour-temp {
                font-size: 1.2em;
                color: #ff6384;
                margin-bottom: 5px;
            }
            .hour-weather {
                font-size: 0.9em;
                color: #666;
            }
        `)
        .appendTo('head');
}

// 加载对比数据
function loadComparisonData() {
    const citiesInput = $('#compareCities').val();
    if (!citiesInput.trim()) {
        alert('请输入要对比的城市');
        return;
    }
    
    $.getJSON(`/api/weather/compare?cities=${citiesInput}`, function(data) {
        if (data.success) {
            drawComparisonChart(data);
        }
    });
}

// 绘制对比图表
function drawComparisonChart(data) {
    const chartDom = document.getElementById('comparisonChart');
    if (!chartDom) return;
    
    if (comparisonChart) {
        comparisonChart.dispose();
    }
    
    comparisonChart = echarts.init(chartDom);
    
    // 提取温度数据
    const cities = data.cities;
    const temperatures = data.data.map(cityData => {
        const tempStr = cityData['实时温度'] || '0℃';
        return parseFloat(tempStr.replace('℃', ''));
    });
    
    const option = {
        title: {
            text: '多城市温度对比',
            left: 'center'
        },
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                return params[0].name + ': ' + params[0].value + '℃';
            }
        },
        xAxis: {
            type: 'category',
            data: cities
        },
        yAxis: {
            type: 'value',
            name: '温度(℃)',
            axisLabel: {
                formatter: '{value} °C'
            }
        },
        series: [{
            name: '温度',
            type: 'bar',
            data: temperatures,
            itemStyle: {
                color: function(params) {
                    const colors = ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de'];
                    return colors[params.dataIndex % colors.length];
                }
            },
            label: {
                show: true,
                position: 'top',
                formatter: '{c}℃'
            }
        }]
    };
    
    comparisonChart.setOption(option);
    
    window.addEventListener('resize', function() {
        comparisonChart.resize();
    });
}

// 比较城市天气
function compareCities() {
    const defaultCities = ['北京', '上海', '广州', '深圳'];
    $('#compareCities').val(defaultCities.join(','));
    loadComparisonData();
}