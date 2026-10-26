# The security release is not yet published as an official Python image.
# Build the verified upstream release using the docker-library/python recipe.
FROM python:3.13.17-slim-bookworm AS python-runtime
ENV PYTHON_VERSION=3.13.18 \
    PYTHON_SHA256=abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68
RUN set -eux; \
    saved_packages="$(apt-mark showmanual)"; \
    apt-get update; \
    apt-get install -y --no-install-recommends dpkg-dev gcc g++ make wget xz-utils \
        libbluetooth-dev libbz2-dev libc6-dev libdb-dev libffi-dev libgdbm-dev \
        liblzma-dev libncursesw5-dev libreadline-dev libsqlite3-dev libssl-dev \
        tk-dev uuid-dev zlib1g-dev ca-certificates; \
    wget -O /tmp/python.tar.xz "https://www.python.org/ftp/python/$PYTHON_VERSION/Python-$PYTHON_VERSION.tar.xz"; \
    echo "$PYTHON_SHA256  /tmp/python.tar.xz" | sha256sum -c -; \
    mkdir -p /usr/src/python; \
    tar -xJf /tmp/python.tar.xz --strip-components=1 -C /usr/src/python; \
    cd /usr/src/python; \
    ./configure --build="$(dpkg-architecture --query DEB_BUILD_GNU_TYPE)" \
        --enable-loadable-sqlite-extensions --enable-optimizations \
        --enable-option-checking=fatal --enable-shared --with-lto --with-ensurepip; \
    make -j2 LDFLAGS="$(dpkg-buildflags --get LDFLAGS) -Wl,--strip-all"; \
    rm python; \
    make -j2 LDFLAGS="$(dpkg-buildflags --get LDFLAGS) -Wl,--strip-all -Wl,-rpath='\$\$ORIGIN/../lib'" python; \
    make install; \
    ldconfig; \
    cd /; \
    rm -rf /usr/src/python /tmp/python.tar.xz; \
    apt-mark auto '.*' >/dev/null; \
    apt-mark manual $saved_packages ca-certificates; \
    find /usr/local -type f -executable -not -name '*tkinter*' -exec ldd '{}' ';' \
        | awk '/=>/ { p=$(NF-1); if (index(p,"/usr/local/")==1) next; sub("^/(usr/)?","",p); print "*"p }' \
        | sort -u | xargs -r dpkg-query --search \
        | awk 'sub(":$","",$1) {print $1}' | sort -u | xargs -r apt-mark manual; \
    apt-get purge -y --auto-remove -o APT::AutoRemove::RecommendsImportant=false; \
    rm -rf /var/lib/apt/lists/*; \
    python -c "import ssl, sqlite3, bz2, lzma, ctypes; import platform; assert platform.python_version() == '$PYTHON_VERSION'"; \
    python -m pip install --no-cache-dir --upgrade pip==26.2.2

FROM python-runtime AS app
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /uvx /usr/local/bin/

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app.py ./
COPY src ./src

EXPOSE 8501

CMD ["uv", "run", "--no-sync", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]

