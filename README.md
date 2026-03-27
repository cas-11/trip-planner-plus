# Trip Planner Agent

<div align="center">

智能旅行规划助手，面向中文场景打造。  
基于 `LangChain + LangGraph` 构建，默认适配阿里云百炼 `DashScope`，并集成高德地图服务完成候选景点、天气、路线与行程生成。

<p>
  <img src="https://img.shields.io/badge/LangGraph-Agent%20Workflow-1f6feb" alt="LangGraph" />
  <img src="https://img.shields.io/badge/LangChain-LLM%20Orchestration-121212" alt="LangChain" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Vue%203-Frontend-42b883" alt="Vue 3" />
  <img src="https://img.shields.io/badge/DashScope-Qwen-orange" alt="DashScope" />
  <img src="https://img.shields.io/badge/Amap-Web%20Service-2f54eb" alt="Amap" />
</p>

</div>

## Overview

这个项目希望把“旅行问答”升级成“可执行的旅行方案生成与修订系统”。

它不只是简单输出一段文本，而是围绕结构化 `TripPlan` 做了完整的前后端闭环：

- 根据城市、日期、偏好生成多日行程
- 集成高德地图获取景点、酒店、天气、路线数据
- 使用 LangGraph 编排候选数据收集与计划生成流程
- 支持在结果页继续输入意见，通过 `plan_revision_skill` 生成新方案
- 前端直接渲染地图、预算、每日景点、餐饮和天气

## Highlights

- 中文优先：提示词、修订能力、行程描述均按中文旅行场景设计
- LangGraph 工作流：把“搜景点、查天气、找酒店、生成计划”拆成稳定节点
- DashScope 默认接入：开箱即用支持阿里云百炼 OpenAI 兼容接口
- Skill 化扩展：已经引入 `plan_revision_skill`，方便后续继续拆分更多能力
- 结构化输出：核心对象是 `TripPlan`，便于前端渲染和二次修改
- 可迭代体验：用户可以基于现有方案继续提需求，而不是每次从头来过

## Architecture

```mermaid
flowchart LR
    A[Vue Result Page] -->|/api/trip/plan| B[FastAPI]
    A -->|/api/trip/revise| B
    B --> C[LangGraph Trip Planner]
    C --> D[Amap Service]
    C --> E[LLM Service]
    E --> F[DashScope / OpenAI-compatible API]
    D --> G[Amap Web Service]
    C --> H[plan_revision_skill]
```

### Backend Layers

- `app/api`: FastAPI 路由层，暴露 `/plan`、`/revise`、地图与 POI 相关接口
- `app/agents`: LangGraph 工作流与主规划器
- `app/services`: 外部服务封装，如 LLM、高德地图、Unsplash
- `app/models`: Pydantic 数据结构，统一前后端协议
- `app/skills`: 以 `SKILL.md + Python` 组合封装可复用能力

### Frontend Layers

- `views/Home.vue`: 输入旅行需求并发起首次规划
- `views/Result.vue`: 展示计划、地图、预算，并支持 AI 修订
- `services/api.ts`: 前端接口调用层
- `types/index.ts`: 前端类型定义

## Core Workflow

初次生成流程：

1. 用户输入城市、日期、偏好、预算倾向等信息
2. 后端通过 LangGraph 节点收集候选景点、天气、酒店
3. LLM 根据候选数据生成结构化 `TripPlan`
4. 服务端做日期、预算、缺失字段的兜底补齐
5. 前端渲染地图、预算、每日安排与天气卡片

二次修订流程：

1. 用户在结果页输入“修改意见”
2. 前端调用 `/api/trip/revise`
3. 后端将“当前计划 + 用户意见”交给 `plan_revision_skill`
4. LLM 输出新的完整 `TripPlan`
5. 前端用新计划直接覆盖当前视图并重新渲染地图

## Project Structure

```text
.
├─ backend
│  ├─ app
│  │  ├─ agents
│  │  │  └─ trip_planner_agent.py
│  │  ├─ api
│  │  │  ├─ main.py
│  │  │  └─ routes
│  │  │     ├─ trip.py
│  │  │     ├─ map.py
│  │  │     └─ poi.py
│  │  ├─ models
│  │  │  └─ schemas.py
│  │  ├─ services
│  │  │  ├─ llm_service.py
│  │  │  ├─ amap_service.py
│  │  │  └─ unsplash_service.py
│  │  └─ skills
│  │     └─ plan_revision_skill
│  │        ├─ SKILL.md
│  │        └─ __init__.py
│  ├─ requirements.txt
│  └─ .env.example
├─ frontend
│  ├─ src
│  │  ├─ services
│  │  ├─ types
│  │  └─ views
│  │     ├─ Home.vue
│  │     └─ Result.vue
│  └─ .env.example
└─ README.md
```

## Quick Start

### 1. Prerequisites

- Python `3.11` or `3.12` recommended
- Node.js `18+`
- 阿里云百炼 `DashScope` API Key
- 高德地图 Web Service API Key
- 高德地图 JS API Key

> 说明：项目当前也能在更高版本 Python 下运行部分功能，但为了减少 LangChain 兼容性 warning，推荐使用 Python 3.11 / 3.12。

### 2. Backend

进入后端目录：

```bash
cd backend
```

安装依赖：

```bash
pip install -r requirements.txt
```

创建 `.env`，可直接参考 [backend/.env.example](backend/.env.example)：

```env
DASHSCOPE_API_KEY=your-dashscope-api-key
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_MODEL=qwen-plus
AMAP_API_KEY=your_amap_api_key_here
```

启动后端：

```bash
python run.py
```

或：

```bash
uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000
```

启动后可访问：

- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`
- `http://localhost:8000/health`

### 3. Frontend

进入前端目录：

```bash
cd frontend
```

安装依赖：

```bash
npm install
```

创建 `.env`，参考 [frontend/.env.example](frontend/.env.example)：

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_AMAP_WEB_JS_KEY=your_amap_web_js_key_here
```

启动前端：

```bash
npm run dev
```

默认访问：

- `http://localhost:5173`

## Environment Priority

后端 LLM 配置优先级如下：

1. `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL_ID`
2. `DASHSCOPE_API_KEY` / `DASHSCOPE_BASE_URL` / `DASHSCOPE_MODEL`
3. `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL`

这意味着：

- 如果你主要使用百炼，只配置 `DASHSCOPE_*` 即可
- 如果以后切换到其他 OpenAI 兼容服务，不需要改业务代码

## API Overview

### Trip

- `POST /api/trip/plan`
  生成一份新的旅行计划
- `POST /api/trip/revise`
  根据当前计划和用户意见生成新方案
- `GET /api/trip/health`
  查看旅行规划服务状态

### Map / POI

- `GET /api/map/poi`
- `GET /api/map/weather`
- `POST /api/map/route`
- `GET /api/poi/photo`
- `GET /api/poi/detail/{poi_id}`

## Skills

项目已经开始引入“工程化 Skill”模式，而不是把所有规则都塞进一个大 prompt。

目前已落地：

- [`plan_revision_skill`](backend/app/skills/plan_revision_skill)

它采用：

- `SKILL.md`
  用来定义修订规则、适用场景、输出约束
- `__init__.py`
  负责读取 `SKILL.md`，组装 prompt，并执行真正的修订逻辑

这种结构有两个好处：

- 产品规则可以更多沉淀在 Markdown 中，便于维护
- 工程侧仍然保留强类型和接口能力，适合接前端和 API

## Roadmap

- [x] 从 HelloAgents 迁移到 LangChain / LangGraph
- [x] 默认适配 DashScope
- [x] 引入 `plan_revision_skill`
- [x] 结果页支持 AI 修订旅行计划
- [ ] 支持修订历史与版本回滚
- [ ] 拆分更多技能模块，如 `itinerary_generation_skill`
- [ ] 增强图片与 POI 数据稳定性
- [ ] 支持多轮对话式持续修改

## Development Notes

- 当前前端类型检查可通过
- 若本地 `vite build` 遇到 `esbuild spawn EPERM`，通常是本机权限或执行策略问题，不一定是代码错误
- 如果使用 PowerShell 且 `npm` 被执行策略拦截，可以尝试使用 `npm.cmd`

## Contributing

欢迎提交 Issue 或 PR。

如果你准备继续扩展这个项目，比较值得优先投入的方向是：

- 多轮会话状态管理
- 更细粒度的技能拆分
- 行程修订差异展示
- 更稳定的图片与候选数据缓存


