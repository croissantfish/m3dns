FROM python:3.15-alpine
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=cache,target=/var/cache/apk \
    sed -i 's/dl-cdn.alpinelinux.org/mirrors.ustc.edu.cn/g' /etc/apk/repositories && \
    apk add curl wget && \
    pip config set global.index-url https://mirrors.ustc.edu.cn/pypi/web/simple && \
    pip install netaddr flask waitress Flask-APScheduler requests alibabacloud-alidns20150109==4.6.1
ADD m3dns /ddns/m3dns
ADD ddns.py /ddns/ddns.py
WORKDIR /ddns
ENTRYPOINT ["waitress-serve", "ddns:app"]
