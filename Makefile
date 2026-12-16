# Taiwan Tree Graph — one command per pipeline stage. `make build` needs network and PROMUS_API_KEY.
.PHONY: fetch build index compare web run export screenshots test

fetch:
	uv run python -m treegraph.fetch.taipei
	uv run python -m treegraph.fetch.newtaipei
	uv run python -m treegraph.fetch.forestry
	uv run python -m treegraph.fetch.campus

build:
	uv run python -m treegraph.ontology
	uv run python -m treegraph.eda
	uv run python -m treegraph.resolve
	uv run python -m treegraph.enrich
	uv run python -m treegraph.extract
	uv run python -m treegraph.build
	uv run python -m treegraph.graphml

index:
	uv sync --extra embed
	uv run python -m treegraph.rag

compare:
	uv run python -m treegraph.compare

web:
	cd web && npm install && npm run build

run:
	uv run uvicorn server.app:app --host 127.0.0.1 --port 8650

export:
	cd web && npm run export

screenshots:
	cd web && npx tsx ../scripts/screenshots.ts

test:
	uv run pytest -q
