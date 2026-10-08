# 배포 운영 안내

## 현재 배포

- URL: https://ls-demo.devfor.link
- 애플리케이션: Streamlit, 내부 포트 `8501`
- 경로: Cloudflare Tunnel → Traefik(`web`,`websecure`, Let's Encrypt) → Sablier → `ls-demo-app-1`
- Portainer 스택: `ls-demo` (id 27), endpoint `local` (id 3), compose `compose.deploy.yaml`
- Git: `https://forgejo.dgst.me/choihunchul/ls-demo`, 추적 ref `refs/heads/main`

## Cloudflare Tunnel

- `~/.cloudflared/config.yml` ingress에 `ls-demo.devfor.link → https://localhost:443`
  (`noTLSVerify: true`) 등록됨, `tunnel route dns`로 CNAME 생성 완료
- 새 도메인 추가 시 ingress 규칙과 `tunnel route dns` CNAME을 한 쌍으로 만들고
  `docker restart cloudflared`로 반영

## CD — 태그 push 시 자동 리빌드 (2026-10-08 설정·검증)

```text
git push origin main
git tag vX.Y.Z && git push origin vX.Y.Z
  → Forgejo repo webhook (id 25, events=push, branch_filter=refs/tags/*)
  → POST https://portainer.devfor.link/api/stacks/webhooks/<uuid>
  → Portainer stack 27 auto-update: git pull + build + redeploy
```

- 태그 push는 트리거일 뿐 배포 대상은 항상 main HEAD
- `AutoUpdate.ForceUpdate=true` + `ForcePullImage=true` — 같은 커밋에 태그만
  붙여도 항상 리빌드. 커밋만 push하면 배포되지 않는다
- webhook URL의 `<uuid>`는 인증 없는 트리거 엔드포인트 — 외부 노출 금지
- 수동 재배포: Portainer UI → Stacks → ls-demo → Pull and redeploy,
  또는 스택 webhook URL에 POST (204=수락)
- 주의: Portainer `POST /api/stacks/{id}/git`은 body의 `env`를 통째로 교체한다.
  API로 git 설정을 바꿀 때 기존 `Env`를 GET해 그대로 포함할 것

## 스택 환경 변수 (Portainer > Environment variables)

| 변수 | 용도 |
| --- | --- |
| `LS_APP_KEY` / `LS_APP_SECRET` | LS증권 API 키. 비어 있으면 LS 조회 비활성, CSV 입력으로 동작 |
| `OPENAI_API_KEY` | OpenAI/OpenRouter 키 |
| `OPENAI_MODEL` / `OPENAI_BASE_URL` | 선택. OpenRouter 자동 감지는 코드 기본값 사용 |
| `ENGINE_ENTRYPOINT` | 선택. 실제 분석 엔진 연결(`모듈:함수`) |

`compose.deploy.yaml`은 `env_file`을 쓰지 않고 위 변수만 주입한다.
Portainer Git checkout의 상대경로 bind는 호스트 경로와 어긋나므로 `data/`,
`runs/`는 절대경로(`/home/choi/workspace/project/ls-demo/{data,runs}`)로
마운트해 기존 로컬 배포 데이터를 그대로 사용한다.

## Sablier (scale-to-zero)

- 그룹 `ls-demo`: idle 1시간 후 컨테이너 stop, 요청 시 wakeup-ko 페이지 후 자동 기동
- 미들웨어 `sablier-ls-demo`는 공유 `conf/traefik/dynamic.yml`에 등록됨
- 라우터 미들웨어: `crowdsec-bouncer@file,global-ratelimit@file,sablier-ls-demo@file`
- `restart: "no"` + healthcheck(`/_stcore/health`)로 Sablier 라이프사이클 표준 준수
- 첫 요청은 컨테이너 기동 시간만큼 wake 페이지가 표시될 수 있다

## 로컬 실행

```bash
uv sync --dev
uv run streamlit run app.py          # 개발
docker compose up -d --build         # compose.yaml + .env (수동 Docker 실행)
```

## 상태 확인

```bash
docker inspect ls-demo-app-1 --format '{{.State.Status}} {{.State.Health.Status}}'
docker logs ls-demo-app-1 --tail=100
curl --fail https://ls-demo.devfor.link/_stcore/health   # ok
docker logs portainer --since 10m | grep ls-demo          # 배포 로그
```

## 데이터 보존

- `./data` → 컨테이너 `/app/data`: DuckDB 실행 장부
- `./runs` → 컨테이너 `/app/runs`: 입력·엔진 결과·LLM 해석 파일

절대경로 bind 마운트이므로 컨테이너/이미지 재생성과 무관하게 유지된다.

## 장애 구분

1. CF 530/터널 오류 → `~/.cloudflared/config.yml` ingress + `docker logs cloudflared`
2. 공개 주소 404 → Traefik 라벨과 `traefik_default` 네트워크 연결 확인
3. Sablier wake 후에도 502 → `docker logs ls-demo-app-1`에서 Python 오류 확인
4. HTTPS 인증서 오류 → Traefik acme 로그 (`docker logs traefik`)
5. 태그 push 후 배포 안 되면 → Forgejo repo webhook 전달 내역, Portainer 스택
   AutoUpdate 설정, `docker logs portainer` 확인
