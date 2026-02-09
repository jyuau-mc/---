# 使用AWS Lambda官方Python 3.10基础镜像
FROM public.ecr.aws/lambda/python:3.10

# 安装Chromium浏览器及其依赖（Amazon Linux 2环境）
RUN yum install -y unzip chromium && yum clean all

# 将依赖文件复制到容器内
COPY requirements.txt ${LAMBDA_TASK_ROOT}

# 安装Python依赖（在容器内执行，确保环境绝对匹配）
RUN pip install -r requirements.txt --no-cache-dir

# 将你的应用代码复制到容器内
COPY lambda_function.py ${LAMBDA_TASK_ROOT}
# 如果有其他.py文件，也需要复制
COPY weather_crawler.py ${LAMBDA_TASK_ROOT}
COPY app.py ${LAMBDA_TASK_ROOT}

# 设置Lambda函数入口
CMD ["lambda_function.lambda_handler"]