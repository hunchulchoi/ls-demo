# 배포 운영 안내

## 현재 배포

- URL: https://ls-demo.devfor.link
- 애플리케이션: Streamlit, 내부 포트 `8501`
- 프록시: 기존 Traefik의 `web`, `websecure` 엔트리포인트
- Docker 네트워크: `traefik_default`
- TLS 및 외부 DNS 프록시: 기존 `devfor.link` 운영 구성 사용
- 배포 확인일: 2026-09-01

## 배포 및 갱신

프로젝트 루트에서 실행합니다.

```bash
docker compose up -d --build
docker compose ps
```

코드나 환경 변수를 변경한 경우 같은 명령으로 컨테이너를 다시 생성합니다. `.env`는
Docker 이미지에 복사되지 않고 `env_file`을 통해 실행 시 주입됩니다.

## 상태 확인

```bash
docker compose ps
docker compose logs --tail=100 app
curl --fail https://ls-demo.devfor.link/_stcore/health
```

정상이면 상태 확인 주소가 `ok`를 반환합니다.

## 데이터 보존

- `./data` → 컨테이너 `/app/data`: DuckDB 실행 장부
- `./runs` → 컨테이너 `/app/runs`: 입력·엔진 결과·LLM 해석 파일

컨테이너와 이미지를 다시 만들어도 두 디렉터리의 파일은 유지됩니다.

## 중지 및 재시작

```bash
docker compose stop
docker compose start
```

서비스 정의를 제거할 때는 `docker compose down`을 사용합니다. `data/`와 `runs/`는
호스트 바인드 마운트이므로 `down`으로 삭제되지 않습니다.

## 장애 구분

1. `docker compose ps`에 컨테이너가 없으면 Docker/Compose 문제를 확인합니다.
2. 컨테이너가 재시작 중이면 `docker compose logs app`에서 Python 오류를 확인합니다.
3. 내부 앱은 정상인데 공개 주소가 404면 Traefik 라벨과 네트워크를 확인합니다.
4. 502면 앱의 `8501` 포트 기동 여부와 `traefik_default` 연결을 확인합니다.
5. HTTPS 인증서 또는 DNS 오류면 Cloudflare와 Traefik 인증서 로그를 확인합니다.
