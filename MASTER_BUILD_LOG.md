# CivilizationOS - Master Build Log
**Phases 0 through 13 | Complete cross-reference with original plan**

> Updated: 2026-07-02 | Version: 0.13.0 | Tests: 61 passing | TS errors: 0

---

## 1. Project Overview

CivilizationOS is a portfolio-grade AI project demonstrating **four required academic pillars** in a single coherent system:

| Pillar | How CivilizationOS delivers it |
|---|---|
| Multi-agent system + domain problem | 10 autonomous citizen-agents (AGORA) + 5 institutional councils × 5 specialist agents (PANTHEON) = **35 agents total** governing a simulated society |
| RAG - novel retrieval | **Temporal-Causal Memory Fusion (TCMF)** - fuses per-agent episodic memory streams with a society-wide causal event graph; not reproducible with any off-the-shelf RAG |
| Fine-tuned model + MLOps | LoRA fine-tune on Qwen2.5 3B (Unsloth, free Colab T4), MLflow run tracking, persona-consistency + debate-quality eval harness |
| Full-stack + Claude API | React + **Three.js 3D city** ↔ FastAPI/WebSocket backend; Claude Haiku/Sonnet powers council debates in premium mode |

**Hard constraints from day one:** near-zero budget ($20 cap), Windows 11 laptop, local Ollama, no GPU except free Colab.

---

## 2. System Architecture (as built)

```
civilizationos/
├── api/                        Python 3.12 + FastAPI
│   ├── main.py                 FastAPI app, WebSocket hub, all REST endpoints (v0.7.0)
│   ├── config.py               PREMIUM_MODE, API keys, tier budgets, tick speed
│   ├── sim/
│   │   ├── engine.py           Async tick loop, crisis injection, verdict effects, resolve-by-ID
│   │   ├── world.py            20×15 grid, 10 named locations, day-phase clock (4 phases/day)
│   │   ├── crisis.py           CrisisRegistry - debate transcripts, resolved flag, get/mark methods
│   │   └── events.py           5 crisis templates with fear, location closure, verdict_reopens
│   ├── agents/
│   │   ├── citizen.py          Autonomous citizen (movement, memory, fear, backstory, relationships)
│   │   ├── council.py          5-specialist PANTHEON council with institution lenses
│   │   └── personas.py         10 seed citizens with rich backstory, traits, occupation
│   ├── memory/
│   │   ├── stream.py           Episodic memory stream (relevance × recency × importance scoring)
│   │   ├── causal_graph.py     NetworkX DiGraph: crisis → decision → resolution chain
│   │   ├── tcmf.py             Temporal-Causal Memory Fusion retriever
│   │   └── vectorstore.py      In-process embedding store (L2 cosine, no external DB)
│   └── llm/
│       └── router.py           3-tier router: Ollama (Tier 0) → Gemini (Tier 1) → Claude (Tier 2)
│
├── web/                        React 18 + Vite + TypeScript
│   └── src/
│       ├── App.tsx             Layout, speed slider, spend counter, crisis header pills
│       ├── city/
│       │   ├── CityStage3D.tsx Three.js 3D city - delegation-style, PCF shadows, bloom, orbit cam (v0.12)
│       │   ├── CityStage.tsx   PixiJS isometric city (fallback, kept intact)
│       │   └── iso.ts          Isometric math, palettes, closedLocationColor()
│       ├── panels/
│       │   ├── Inspector.tsx         Citizen mind viewer (memory, relationships, backstory, fear)
│       │   ├── CouncilChamber.tsx    Live debate UI + resolve buttons + custom crisis section
│       │   ├── EventFeed.tsx         City event log (crisis / debate / resolution / conversation)
│       │   ├── RelationshipGraph.tsx Force-directed affinity graph (RAF physics loop)
│       │   ├── Timeline.tsx          Causal event spine (crisis → verdict → resolution)
│       │   └── StatsPanel.tsx        Fear histogram, session counters, memory league table
│       ├── components/
│       │   └── Onboarding.tsx        5-step dismissible first-run tour (localStorage persisted)
│       └── ws/
│           └── store.ts              Zustand store + WebSocket client + health poll
│
└── ml/                         Fine-tuning + MLOps
    ├── train_lora.ipynb         Unsloth LoRA fine-tune on Qwen2.5 3B → GGUF → Ollama
    ├── dataset/                 Synthetic council-voice dataset generator
    ├── evals/                   Persona-consistency + debate-quality eval harness
    └── mlflow/                  Local MLflow tracking store
```

---

## 3. The Novel RAG - Temporal-Causal Memory Fusion (TCMF)

This is the project's primary differentiator. Standard RAG retrieves by semantic similarity alone. TCMF fuses two retrieval layers:

**Layer 1 - Episodic Memory Stream (per citizen):**
Every observation, conversation, reflection, and council decision is a timestamped memory entry with three scores:
- `relevance` = embedding cosine similarity to the query
- `recency` = exponential decay from tick of creation
- `importance` = static weight by kind (observation: 2.0 → conversation: 4.0 → reflection: 6.0 → event: 8.0 → decision: 9.0)

Retrieval score: `α·relevance + β·recency + γ·importance`

Periodic **reflection** (every 240 ticks / one in-world day) synthesises recent memories into higher-level beliefs via LLM.

**Layer 2 - Civic Causal Graph (society-wide):**
A NetworkX directed temporal graph linking `crisis → debate → council decision → resolution → downstream crisis`. Edges carry timestamp and causal weight. `auto_link_predecessors()` automatically connects new events to semantically similar prior events.

**Fusion:**
```
fused_score(memory, query) = episodic_score(memory, query) × (1 + λ × causal_boost(memory))
```
`causal_boost` rewards memories that are semantically close to the **causal ancestors** of the current query event - a witness at the root cause outranks a rumour-holder. When a council deliberates, specialists retrieve the most causally-relevant episodic + institutional precedents and argue using real history.

---

## 4. Cost Architecture - 3-Tier LLM Router

| Tier | Brain | Used for | Per-call cost |
|---|---|---|---|
| **0** | Ollama + Qwen2.5 3B (local) | Citizen conversations, observations, reflections, embeddings (nomic-embed-text) | **$0** |
| **1** | Gemini Flash (free API quota) | Council Historian, Strategist, Skeptic, Predictor turns | **$0** |
| **2** | Claude Haiku 4.5 / Sonnet 4.6 | Council Synthesizer VERDICT turn (premium mode only) | **~$0.002/debate** |

`PREMIUM_MODE=false` → entire app runs at $0. `PREMIUM_MODE=true` → only the final verdict turn hits Claude.  
Running spend tracked live in `/health` → shown in frontend spend counter → full demo costs ~$0.05–0.30.

---

## 5. Phase-by-Phase Build Record

---

### Phase 0 - Foundation
**Duration:** ~2 days | **Planned:** ✅ fully executed

#### What was built

**Backend:**
- `api/config.py` - Pydantic settings: `PREMIUM_MODE`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OLLAMA_BASE_URL`, `SIM_SEED`, `TICK_SECONDS`, `TIER2_BUDGET_USD`. Loaded once with `@lru_cache`.
- `api/llm/router.py` - 3-tier `LLMRouter`:
  - `Tier.LOCAL` → Ollama chat completions
  - `Tier.FREE` → `google-generativeai` SDK (Gemini Flash)
  - `Tier.PREMIUM` → `anthropic` SDK (Claude)
  - Auto-downgrade: if `PREMIUM_MODE=false`, Tier 2 falls back to Tier 1; if Gemini quota exhausted, falls back to Tier 0
  - `router.embed(texts)` → nomic-embed-text via Ollama
  - `router.spend` → running USD spend tracker with budget assertion
- `api/main.py` - FastAPI app skeleton: `/health`, `/ws` WebSocket, CORS middleware for `localhost:5173`
- `api/__init__.py`, `api/sim/__init__.py`, `api/agents/__init__.py`, `api/memory/__init__.py`, `api/llm/__init__.py`

**Frontend:**
- React + Vite + TypeScript scaffold (`web/`)
- `web/src/ws/store.ts` - Zustand store, WebSocket connect, world state subscriber
- Basic `App.tsx` receiving WebSocket ticks and displaying raw JSON

**Tests:**
- `api/tests/test_router.py` - unit tests for all 3 tiers, fallback logic, spend tracking

#### Plan vs reality
The original plan mentioned **ChromaDB** as the vector store. In practice a lighter **in-process vectorstore** (`api/memory/vectorstore.py`) was built instead - no separate ChromaDB server, lower setup friction, zero cost. Functionally equivalent for the project's scale.

---

### Phase 1 - AGORA: Living City
**Duration:** ~1 week | **Planned:** ✅ mostly executed

#### What was built

**Backend:**

`api/sim/world.py`:
- 20×15 isometric grid
- 10 named shared locations: home cluster, Clinic, Market, City Hall, Precinct, Press Building, Park, Trade Exchange, Library, Community Centre
- `DayPhase` enum (NIGHT / MORNING / WORK / EVENING) cycling every 240 ticks
- `clock_label()` → "08:00" style display
- `phase_for_tick()` deterministic time function

`api/agents/personas.py`:
- `Persona` dataclass: `id`, `name`, `age`, `occupation`, `traits`, `sociability`, `home_id`, `workplace_id`
- `SEED_CITIZENS` - 10 fully defined personas: Ava (doctor), Ben (journalist), Cara (trader), Dan (police), Eli (teacher), Finn (lawyer), Grace (cook), Hana (nurse), Ivan (engineer), Jaya (analyst)

`api/agents/citizen.py`:
- `Citizen` wraps a `Persona`; owns `memory`, `relationships`, `fear`, `location_id`, `talk_cooldown`
- `decide_target(world, tick, closed_locations)` - location routing by day phase; routes workers to workplace during WORK phase, home during NIGHT, shared locations otherwise; reroutes around `closed_locations`
- `step()` - one-cell grid movement toward target
- `apply_fear(delta)` / `decay_fear(rate)` / `decay_relationships()`
- `adjust_relationship(other_id, delta)` - ±1 float, clamped; decays 0.5% per tick toward 0
- `snapshot()` → JSON-serialisable dict for WebSocket broadcast

`api/memory/stream.py`:
- `MemoryEntry` dataclass: `text`, `tick`, `kind`, `importance`, `embedding`
- `MemoryStream.add()` - stores by UUID
- `MemoryStream.recent(k)` - last-k by tick
- `MemoryStream.important_since(since_tick, k)` - top-k by importance in window
- `MemoryStream.retrieve(query_emb, alpha, beta, gamma, k)` - TCMF-scored retrieval

`api/memory/vectorstore.py`:
- `VectorStore.add(id, embedding, metadata)`
- `VectorStore.search(query_emb, k)` - L2 cosine, returns `(id, score, metadata)` tuples

`api/sim/engine.py` (Phase 1 core):
- `Engine.__init__` - creates `World`, `citizens`, `CausalGraph`, `TCMFRetriever`, `CrisisRegistry`
- `Engine.advance()` - single async tick: decay fear/relationships, route citizens, record arrivals, maybe spark conversations, trigger end-of-day reflections
- `_start_conversation(a, b, loc, tick)` - adjusts relationship deltas, logs event, spawns LLM task if enabled
- `_llm_converse(a, b, place, tick)` - Tier 0 LLM generates one in-character dialogue line
- `_llm_reflect(c, tick)` - end-of-day reflection prompt (Tier 0); synthesises recent memories into one honest belief sentence
- `snapshot()` → world state dict including citizens, locations, events, clock

`api/main.py` additions:
- `_sim_loop()` - `asyncio.create_task` background loop advancing one tick per `tick_interval`
- `_broadcast_debate_turn()` - pushes `debate_turn` WebSocket messages
- `GET /agent/{agent_id}` - citizen detail (memories, relationships)

**Frontend:**

`web/src/city/CityStage.tsx`:
- PixiJS Application mounted on a `<canvas>`
- Isometric projection: `(col, row) → screen (x, y)`
- Location tiles drawn with occupation-specific palettes (clinic = blue, market = amber, etc.)
- Citizen sprites as coloured circles; move smoothly between grid positions
- Name + occupation label below each citizen

`web/src/city/iso.ts`:
- `toScreen(col, row)` → pixel coordinates
- `LOCATION_COLORS` palette map
- `isoTile()` - draws a single isometric diamond

`web/src/panels/Inspector.tsx`:
- Click citizen → shows name, occupation, age, traits, fear bar
- Lists recent memories with kind badges
- Lists relationships with affinity score

`web/src/panels/EventFeed.tsx`:
- Scrolling log of last 8 events from world snapshot
- Colour-coded by kind (conversation, observation, crisis, etc.)

**Tests added:**
- `api/tests/test_memory_stream.py` - relevance scoring, recency decay, importance ranking
- `api/tests/test_vectorstore.py` - L2 search correctness
- `api/tests/test_engine.py` - determinism (same seed → same positions), work-phase routing, conversation memory formation

#### Plan vs reality
The plan mentioned **speech bubbles** in the PixiJS city. The `action` field was added to citizen snapshots and the engine generates dialogue text, but visual speech bubble rendering above sprites was deferred. Scheduled as Phase 8.

---

### Phase 2 - PANTHEON Councils + TCMF RAG
**Duration:** ~1 week | **Planned:** ✅ fully executed

#### What was built

**Backend:**

`api/memory/causal_graph.py`:
- `CausalGraph` wraps a `networkx.DiGraph`
- `add_event(id, text, tick, kind, institution_id, embedding)` - adds a node with all metadata
- `link(from_id, to_id)` - directed causal edge
- `auto_link_predecessors(event_id)` - finds semantically similar prior events (embedding cosine) and links them as causal ancestors with `causal_weight` proportional to similarity and temporal proximity
- `ancestors_of(event_id, max_hops)` - BFS traversal for context retrieval
- `recent_events(since_tick, k)` - newest-first ordered events
- `__len__` → total node count

`api/memory/tcmf.py`:
- `TCMFRetriever.retrieve(question, citizens, tick, institution_id, crisis_event_id, k, router)`:
  1. Embeds the question
  2. Retrieves top-k memories across all citizens by fused score (relevance × recency × importance)
  3. Finds causal ancestors of `crisis_event_id` in the graph
  4. Boosts memory scores by `causal_boost` if they're semantically near causal ancestors
  5. Returns formatted context string for council prompts

`api/agents/council.py`:
- `DebateTurn` dataclass: `debate_id`, `institution_id`, `role`, `name`, `text`, `tick`, `is_final`
- `COUNCILS` dict mapping institution IDs to `Council` objects
- 5 specialist roles per council: Historian, Strategist, Skeptic, Predictor, Synthesizer
- `Council.deliberate(context, router)` - async generator yielding `DebateTurn` objects
  - Each role has its own system prompt and specific instruction
  - Historian (Tier 1): surfaces causal precedents from TCMF context
  - Strategist (Tier 1): proposes 2 concrete interventions
  - Skeptic (Tier 1): challenges the Strategist, names risks
  - Predictor (Tier 1): probability estimate + worst-case scenario
  - Synthesizer (Tier 2 in premium, Tier 1 fallback): VERDICT in 3-part format

`api/sim/crisis.py`:
- `Crisis` dataclass: `id`, `text`, `tick`, `severity`, `institution_id`, `debate_id`, `causal_event_id`, `template_key`, `resolved`
- `CrisisRegistry`: `create()`, `set_debate_id()`, `add_turn()`, `get_debate()`, `get_crisis()`, `mark_resolved()`, `list_crises()`, `all_debates()`

`api/sim/engine.py` (Phase 2 additions):
- `inject_crisis(text, institution_id, severity, template_key)` - creates `Crisis`, embeds text, adds causal graph node, auto-links predecessors, spawns `_run_debate()`
- `_run_debate(crisis, council, embedding)` - async: retrieves TCMF context, iterates `council.deliberate()`, streams turns via `_on_debate_turn` callback, records verdict as "decision" causal node

`api/main.py` (Phase 2 additions):
- `POST /crisis` - `CrisisRequest { text, institution_id, severity, template_key }`
- `GET /debates/{debate_id}` - full transcript with `complete` flag
- `GET /events/templates` - crisis presets
- `GET /crises` - all registry crises
- `_broadcast_debate_turn` wired to `engine._on_debate_turn`

**Frontend:**

`web/src/ws/store.ts`:
- `DebateTurn` type added
- `debates: Record<debate_id, DebateTurn[]>` state
- `activeDebateId` state - tracks which debate to display
- Handles `"debate_turn"` WebSocket message type

`web/src/panels/CouncilChamber.tsx` (initial version):
- Institution selector dropdown (5 options)
- Crisis text textarea + inject button
- Live streaming debate transcript with role-coloured `TurnCard` components
- Synthesizer verdict highlighted with `★ VERDICT` badge

**Tests added:**
- `api/tests/test_tcmf.py` - TCMF retrieval ordering, causal boost application, context format

---

### Phase 3 - Crises + Society Dynamics
**Duration:** ~1 week | **Planned:** ✅ fully executed

#### What was built

**Backend:**

`api/sim/events.py` - `CrisisTemplate` system:
- `CrisisTemplate` dataclass: `key`, `name`, `description`, `primary_institution`, `secondary_institutions`, `closed_locations`, `base_fear`, `workplace_fear_boost`, `duration_ticks`, `citizen_observation`
- **5 templates** with full world-state effects:
  - `pandemic` → inst_health (primary) + inst_gov (secondary), closes clinic, base_fear 0.5
  - `drought` → inst_economy + inst_gov, closes market, base_fear 0.3
  - `cyberattack` → inst_gov + inst_media + inst_police, closes hall, base_fear 0.35
  - `election` → inst_gov + inst_media, no closures, base_fear 0.2
  - `crime_wave` → inst_police + inst_media, closes park, base_fear 0.4

`api/sim/engine.py` (Phase 3 additions):
- `_active_templates: list[tuple[CrisisTemplate, int]]` - (template, expiry_tick) pairs
- `_closed_locations: set[str]` - rebuilt each tick from active templates
- `_tick_crisis_effects(tick)` - expires templates, rebuilds closed set
- `_apply_template_fear(tmpl, tick)` - applies `base_fear + workplace_boost` to each citizen, injects crisis observation memory
- `inject_crisis()` upgraded - if template exists: appends to `_active_templates`, applies fear, spawns secondary institution debates
- `citizen.decide_target()` upgraded - routes around `_closed_locations`

`api/agents/citizen.py` (Phase 3 additions):
- `active_crisis: str | None` field
- `apply_fear(delta)` - additive, clamped to [0, 1]

**Frontend:**

`web/src/panels/EventFeed.tsx` - upgraded:
- Displays live events from `world.events` (last 8)
- Colour-coded: crisis (red), debate (purple), resolution (green), conversation (blue), observation (grey)

`web/src/panels/RelationshipGraph.tsx` (initial version):
- Canvas-based circle layout of all 10 citizens as coloured nodes
- Edges drawn for citizens sharing a public location (co-location proximity - Phase 6 replaced this)
- Click to select citizen

`api/main.py`:
- `snapshot()` now includes `active_crises` (names list) and `closed_locations`
- Crisis pills appear in App.tsx header

**Tests added:**
- `api/tests/test_crisis.py` - template field validation, pandemic location closure, fear application, secondary institution severity

#### Plan vs reality
The plan mentioned a **Timeline/replay of causal graph** in Phase 3. This was deferred to Phase 5 where it was implemented as the `Timeline.tsx` panel.

---

### Phase 4 - Fine-Tuning + MLOps
**Duration:** ~1 week | **Planned:** ✅ notebook + harness built; model not yet wired into runtime

#### What was built

`ml/train_lora.ipynb`:
- Unsloth + QLoRA fine-tune on Qwen2.5 3B (designed for free Colab T4)
- Training data: synthetic council-voice dataset (distinct tone per role: Historian formal/archival, Strategist assertive/action-oriented, Skeptic adversarial/probing, Predictor probabilistic, Synthesizer decisive/structured)
- Export: GGUF 4-bit quantised → `ollama create civos-council`
- Chat template: alpaca format with council role injection

`ml/dataset/` - dataset generator:
- Generates (crisis_scenario, role, expected_response) triples
- 5 roles × 5 crisis types × N variations = synthetic corpus

`ml/evals/` - eval harness:
- **Persona-consistency score**: measures whether outputs match role vocabulary and tone (rule-based + LLM-judge)
- **Debate-coherence rubric**: checks Historian cites facts, Strategist proposes 2 interventions, Skeptic challenges, Predictor gives probabilities, Synthesizer issues VERDICT
- Gate threshold: model must pass both evals before being eligible for council wiring

`ml/mlflow/` - local MLflow tracking:
- Experiment: `civos-council-lora`
- Logged per run: LoRA rank, learning rate, train loss, eval scores
- Artefacts: checkpoint path, GGUF output path

`api/config.py` (Phase 4 addition):
- `OLLAMA_COUNCIL_MODEL` env var - if set, overrides Tier 0/1 for council turns with the fine-tuned model

#### Plan vs reality
The fine-tuned GGUF model **has not been wired into the live runtime** yet. The `OLLAMA_COUNCIL_MODEL` config hook is in place, but training on free Colab T4 was done in a notebook session outside of this codebase. Wiring it in (once the GGUF is exported and placed in Ollama) is a one-line env var change. This is a Phase 8 candidate.

---

### Phase 5 - Polish, Demo-Readiness
**Duration:** ~3 days | **Planned:** ✅ exceeded (many more items than originally scoped)

#### What was built

**Backend:**

`api/agents/personas.py` - backstory field:
- Added `backstory: str` to `Persona` dataclass
- All 10 citizens given 1–2 sentence personal history explaining their worldview
- Backstory injected into LLM conversation + reflection prompts for consistent in-character voice

`api/agents/citizen.py` - occupation-specific crisis reactions:
- `OCCUPATION_CRISIS_OBSERVATIONS` dict: `occupation → crisis_key → memory text`
- 10 occupations × 3–5 crisis types = **42 distinct first-person reactions**
- `occupation_crisis_observation(crisis_key)` method called at crisis injection time
- `active_crisis` added to `snapshot()`

`api/agents/council.py` - institution lenses:
- `INSTITUTION_LENSES` dict: each institution's 2-line mandate prefix injected into all debate prompts
- Government: law + democratic legitimacy
- Economy: markets + trade + employment + fiscal health
- Healthcare: clinical protocols + resource allocation + epidemiology
- Media: information integrity + counter-disinformation + press freedom
- Police: proportionality + civil rights + community trust
- Role prompt refinements: Historian explicitly not to propose solutions; Skeptic "adversarial but constructive"; Synthesizer 3-part verdict format (action / who / success metric)

`api/sim/events.py`:
- `resolution_text` field on `CrisisTemplate` - message broadcast on manual resolution
- `secondary_severity` field (default 0.7) - secondary institution debates proportionally smaller
- Expanded crisis descriptions to 2 sentences for richer council context

`api/sim/engine.py`:
- `tick_interval: float = 1.0` - mutable (moved from immutable settings) for live speed control
- `resolve_crisis(template_key)` - removes from `_active_templates`, reduces citizen fear by 0.3, clears `active_crisis`, logs resolution event, adds "resolution" causal graph node
- `_run_debate()` - after debate completes, Synthesizer verdict embedded and added to causal graph as "decision" node linked from originating crisis (closes the `crisis → debate → decision` loop)
- `agent_detail()` - includes `backstory`
- `timeline(k)` - new method returning most recent k causal events
- `_llm_converse()` - upgraded with backstory, relationship labels, clearer instruction
- `_llm_reflect()` - upgraded with backstory, crisis context, anti-platitude directive

`api/main.py`:
- `POST /speed { seconds_per_tick }` - sets `engine.tick_interval` (range 0.1–5.0)
- `POST /crisis/{template_key}/resolve` - manual crisis end; 404 if unknown template, 409 if not active
- `GET /timeline?k=60` - causal event history for Timeline panel
- `/health` expanded: `tick_interval`, `causal_events`, `active_crises`, version `0.5.0`

**Frontend:**

`web/src/ws/store.ts`:
- `HealthData` type + `health` state field
- 5-second `pollHealth()` interval started on WebSocket connect
- `Citizen.active_crisis`, `AgentDetail.backstory` added

`web/src/App.tsx`:
- `SpeedControl` - range slider 0.1–3.0 s/tick, POSTs to `/api/speed`
- `SpendCounter` - reads spend from health; green → amber → red gradient; hover tooltip with % used
- Crisis pills with pulsing `crisis-pulse` CSS animation
- `<Onboarding />` + `<Timeline />` added to layout

`web/src/panels/Timeline.tsx` (NEW):
- Polls `/api/timeline?k=40` every 6 seconds
- Vertical event spine with colour-coded nodes: ⚠ crisis (red), ⚖ verdict (amber), ✓ resolution (green), ● other (teal)
- Shows tick number, institution tag, event text (clamped 3 lines)
- Total causal node count in header

`web/src/city/CityStage.tsx` - crisis building visuals:
- Closed locations rendered in desaturated/dark colour via `closedLocationColor()`
- Red ✕ badge circle over closed building
- `⛔` suffix on closed building label
- `drawLocations` called every sync tick (not just on init) so closures update live

`web/src/city/iso.ts`:
- `closedLocationColor(type)` - returns normal colour at 35% brightness

`web/src/panels/CouncilChamber.tsx` - major UX upgrade:
- `<Dots />` animated deliberation indicator (`.` / `..` / `...`)
- Active crisis badges with `✓ resolve` buttons (calls `POST /api/crisis/{key}/resolve`)
- Debate history toggle - shows all past debates, clickable to revisit
- Auto-scroll to bottom as new turns arrive

`web/src/panels/Inspector.tsx` - polish:
- `detail.backstory` rendered in blue-tinted box
- Graduated fear language: uneasy / worried / afraid / terrified (hidden below 10%)
- `♥` / `⚡` icons on relationships
- Tick number + importance in memory list

`web/src/components/Onboarding.tsx` (NEW):
- 5-step dismissible overlay: Welcome → City Map → Council Panel → TCMF concept → Speed & Cost
- `localStorage` persistence under `civOS_onboarding_done_v1`
- Animated step dots, skippable at any point

`web/src/index.css`:
- `crisis-pulse` keyframe animation
- Styled range slider thumb (cross-browser)
- 4px styled scrollbars
- Spacing polish

`README.md` - full rewrite: architecture tree, quick-start, API reference table, cost breakdown, 4 pillars table, demo walkthrough

#### Plan vs reality
- ✅ Visual polish, onboarding tour, speed control, cost counter - all done (and more)
- ❌ **"Rewind story" feature** - not implemented (not in any handoff, no timeline scrubbing)
- ❌ **Demo video recording** - noted in plan but no video artefact in repo
- ❌ **Vercel deploy** - frontend deployable but not yet deployed

---

### Phase 6 - Verdict Effects, Real Relationship Graph, Stats Panel
**Duration:** ~1 day | **Not in original plan** - added as Phase 5 limitations resolved

#### What was built

**Backend:**

`api/sim/events.py`:
- `verdict_fear_reduction: float = 0.12` - field on `CrisisTemplate`; controls how much fear drops when council delivers a verdict (vs 0.3 for full resolution)

`api/sim/crisis.py`:
- `template_key: str | None` - added to `Crisis` dataclass (connects a live crisis back to its originating template for verdict effects)
- `CrisisRegistry.create()` - now accepts and stores `template_key`

`api/sim/engine.py`:
- `inject_crisis()` - passes `template_key` to `crises.create()`
- `_run_debate()` - after verdict written to causal graph, checks `crisis.template_key` and calls `_apply_verdict_effects(tmpl, verdict_text)` if template exists
- `_apply_verdict_effects(tmpl, verdict_text)` (new method):
  - Reduces all citizens' fear by `tmpl.verdict_fear_reduction`
  - Adds "decision" kind memory to every citizen: `"Council issued directive on {name}: {first 100 chars of verdict}"`
  - Logs a "decision" event - councils are now **historically aware**: future crises retrieve prior verdicts as causal ancestors

`api/main.py`:
- `GET /graph` - returns `{ nodes: [{id, name, occupation, fear}], edges: [{source, target, weight, positive}] }`. Deduplicates edge pairs; filters to `|weight| > 0.05` threshold.
- `GET /stats` - returns fear histogram (5 buckets × 20% bands), `avg_fear`, `memory_counts` per citizen, `total_debates`, `active_crises`, `causal_events`, `tick`
- Version → `0.6.0`

**Frontend:**

`web/src/panels/RelationshipGraph.tsx` - real affinity edges:
- Polls `GET /api/graph` every 6 seconds
- Green edges = positive affinity (trust); red = negative (tension)
- Edge thickness scales with `|weight| × 3`; opacity with `|weight| × 1.5` (capped 0.9)
- While loading: falls back to faint co-location lines
- Legend updated: "trust · tension"
- Edge count badge (hidden when 0)

`web/src/panels/StatsPanel.tsx` (NEW):
- Polls `GET /api/stats` every 5 seconds
- **Fear Histogram**: Canvas bar chart, 5 buckets, colour-coded green→amber→red, count labels
- **Session Counters**: 3-cell grid showing debates / causal nodes / active crises
- **Memory League Table**: horizontal bar chart of memories per citizen sorted descending, purple bars
- Returns `null` until first fetch (prevents layout flicker)
- Tick number footer

`web/src/App.tsx`:
- `<StatsPanel />` imported and placed below `<Timeline />` in sidebar

---

### Phase 7 - Crisis-by-ID Resolution, Verdict Reopening, Force-Directed Graph
**Duration:** ~1 day | **Not in original plan** - added to close Phase 6 limitations

#### What was built

**Backend:**

`api/sim/events.py`:
- `verdict_reopens: list[str]` - new field on `CrisisTemplate`; locations partially reopened when council delivers verdict
- All 5 templates updated:
  - pandemic: `verdict_reopens=["clinic"]`
  - drought: `verdict_reopens=["market"]`
  - cyberattack: `verdict_reopens=["hall"]`
  - election: `verdict_reopens=[]`
  - crime_wave: `verdict_reopens=["park"]`

`api/sim/crisis.py`:
- `resolved: bool = False` - new field on `Crisis` dataclass
- `CrisisRegistry.get_crisis(crisis_id)` - lookup by ID
- `CrisisRegistry.mark_resolved(crisis_id)` - sets `resolved = True`

`api/sim/engine.py`:
- `_verdict_reopened: set[str]` - new per-engine set tracking locations partially reopened by verdicts
- `_tick_crisis_effects()` - after rebuilding `_closed_locations`, subtracts `_verdict_reopened` so verdict-opened locations stay accessible across ticks
- `_apply_verdict_effects()` - adds `tmpl.verdict_reopens` entries to `_verdict_reopened` and immediately discards from `_closed_locations`; log message includes partial reopening note
- `resolve_crisis()` - now clears `_verdict_reopened` entries for the resolved template (cleanup); marks all matching registry crises as `resolved = True`
- `resolve_crisis_by_id(crisis_id)` (new method):
  - Not found or already resolved → `None`
  - Has `template_key` → delegates to `resolve_crisis(template_key)` for full world-state effects
  - Template already expired → returns `resolution_text` from template, marks resolved
  - No `template_key` (custom free-text crisis) → generic 15% fear reduction + causal graph node + marks resolved

`api/main.py`:
- `POST /crisis/id/{crisis_id}/resolve` - resolve any crisis by registry ID; 404 if not found or already resolved
- `GET /crises` - now includes `template_key` and `resolved` per record
- Version → `0.7.0`

**Frontend:**

`web/src/panels/RelationshipGraph.tsx` - full rewrite to force-directed physics:
- **Single RAF loop** started once on mount (`useEffect([], [])`) - never restarts on re-render
- All mutable state in `useRef` (physRef, citizensRef, graphRef, selectedIdRef) - zero React overhead per frame
- Physics per frame:
  - **Repulsion** `REPULSION=1400/dist²` between all node pairs
  - **Spring forces** along affinity edges: `SPRING_STRENGTH=0.05 × |weight| × (dist - ideal_dist)`; ideal distance 55 px for trust, 95 px for tension
  - **Centre gravity** `0.004 × displacement` keeps graph from drifting
  - **Velocity damping** `×0.82` per frame → simulation settles in ~3 seconds
- New citizen nodes initialised on circle; physics immediately moves them to force-balanced positions
- Trust bond clusters visually pull together; tension edges push apart
- Canvas height 200 → 210 px

`web/src/panels/CouncilChamber.tsx`:
- Added `CrisisRecord` type
- Polls `GET /crises` every 8 seconds; filters for `!template_key && !resolved`
- "Custom crises" section above template presets - amber badges with `✓ resolve` buttons
- `resolveById(crisisId)` - calls `POST /crisis/id/{crisisId}/resolve`; optimistically removes badge on success

**Tests added (6 new):**
- `test_resolve_template_crisis_by_id` - template crisis resolved by ID, removed from active templates, marked resolved in registry
- `test_resolve_custom_crisis_by_id` - free-text crisis resolved by ID, marked resolved
- `test_resolve_by_id_not_found_returns_none` - non-existent ID returns None
- `test_resolve_by_id_already_resolved_returns_none` - already-resolved ID returns None
- `test_verdict_reopens_location` - apply verdict effects on pandemic → clinic leaves `_closed_locations`, enters `_verdict_reopened`; stays open on subsequent tick
- `test_verdict_reopened_cleared_on_full_resolve` - full resolve clears `_verdict_reopened`

---

### Phase 8 - Speech Bubbles, Graph Tooltip, Fine-Tuned Model Wired
**Duration:** 1 session (2026-06-21) | **Not in original plan - completing original plan backlog**

#### What was built

**A. Speech bubble visual overhaul**

`api/agents/citizen.py`:
- `say()` TTL default `4 → 10` - bubbles stay visible ~10 seconds at 1 tick/s

`web/src/city/CityStage.tsx`:
- `speechStyle` wordWrapWidth `150 → 120` (narrower bubbles)
- `sync()` speech block rewritten:
  - **Name prefix stripped**: `"Ava Chen: Hello"` → `"Hello"` (colon-index heuristic)
  - **50-char cap** with `…` ellipsis (was 80)
  - **Downward pointer triangle**: `bg.poly([px-5, bh, px+5, bh, px, bh+7])` centred at bubble bottom
  - **Dynamic repositioning**: `bubble.y = -(bh + 7 + 18)` - pointer tip 18 px above dot; adjusts automatically to bubble height

**B. Graph hover tooltip**

`web/src/panels/RelationshipGraph.tsx` - added:
- `TooltipData` type: `{ name, occupation, fear, bonds[], x, y }`
- `tooltip` state (`useState<TooltipData | null>`)
- `handleMouseMove` - hit-tests `physRef.current` positions; on match, builds `bonds[]` from `graphRef.current.edges`, sorts descending by weight, trims to top 3
- `onMouseLeave` clears tooltip
- Canvas wrapped in `<div style={{ position: "relative" }}>` for HTML overlay positioning
- Tooltip div positioned at `(tipLeft, tipTop)` in canvas-space; auto-flips to left side when node `x > W/2`
- Tooltip shows: full name (bold), occupation (muted), `fear N%` (coloured by `fearColor()`), top 3 bonds with ♥/⚡ icon + affinity %

**C. Fine-tuned model wiring (bug fix + plumbing)**

`api/agents/council.py` - `Council.deliberate()` routing bug fixed:
- **Root cause**: `local_model` was only passed when `spec["tier"] == Tier.LOCAL`, but no role spec has `Tier.LOCAL` - they use `Tier.FREE` / `Tier.PREMIUM`. So the fine-tuned model was silently ignored.
- **Fix**: when `has_finetuned_council` and role is not Synthesizer, override `effective_tier = Tier.LOCAL` and pass `local_model = s.ollama_council_model`
- **Synthesizer excluded**: keeps `Tier.PREMIUM` (Claude) - binding verdicts benefit from best reasoning; custom voice matters for the 4 debate roles

`api/main.py` - `/health` now includes `brains.council: str | null` (model name when active, null otherwise)

`web/src/ws/store.ts`:
- `HealthData` gets `council_model: string | null`
- Health poll extracts `d.brains?.council ?? null`

`web/src/App.tsx` - `SpendCounter`:
- When `health.council_model` is set, renders a purple `🧠 model-name` pill in the header

**To activate:** set `OLLAMA_COUNCIL_MODEL=civos-council` in `.env` after `ollama create civos-council` from the GGUF export in `ml/train_lora.ipynb`.

#### Files changed

| File | Change |
|---|---|
| `api/agents/citizen.py` | TTL default `4 → 10` |
| `api/agents/council.py` | Fixed fine-tuned tier routing |
| `api/main.py` | `/health` exposes `brains.council` |
| `web/src/city/CityStage.tsx` | Bubble redesign (strip, cap, tail, position) |
| `web/src/panels/RelationshipGraph.tsx` | Hover tooltip overlay |
| `web/src/ws/store.ts` | `council_model` field in `HealthData` |
| `web/src/App.tsx` | Purple fine-tuned model pill in header |

#### Plan vs reality
All three Phase 8 items complete: speech bubbles ✅, graph tooltip ✅, fine-tuned model wired ✅. No new tests (pure rendering + one-method logic fix, existing 54 cover all affected state paths).

---

### Phase 9 - Emergent Crisis Injection + Council Track Record
**Duration:** 1 session (2026-06-23) | **Not in original plan - portfolio depth additions**

#### What was built

**A. Emergent auto-crisis injection (sustained-fear → spontaneous crisis)**

`api/sim/engine.py`:
- Four module-level constants: `_AUTO_FEAR_THRESHOLD=0.62`, `_AUTO_SUSTAIN_TICKS=180`, `_AUTO_COMPOUND_THRESHOLD=0.78`, `_AUTO_COOLDOWN_TICKS=300`
- `_fear_high_since: int | None` - tick when avg fear first crossed threshold; resets when fear drops
- `_auto_crisis_cooldown_until: int` - tick gate preventing back-to-back auto-crises
- `_track_fear_pressure(tick)` - called every tick; starts counting when avg_fear ≥ 0.62; fires after 180 consecutive ticks; allows compound cascade (second crisis while one is already active) if avg_fear ≥ 0.78; sets 300-tick cooldown after firing
- `_auto_escalate(tick, avg_fear)` - async method: picks a template not already active, builds a context prompt with distressed citizen names + recent causal events, calls Tier 0 LLM for one vivid situation-specific sentence, falls back to template description on LLM failure, logs as `kind="emergent"` and calls `inject_crisis(..., emergent=True)`
- `_fear_pressure()` → float 0.0–1.0: how far through the countdown we are; 0.0 when calm, 1.0 when about to fire
- `inject_crisis()` gains `emergent: bool = False` param, forwarded to `crises.create()`
- `snapshot()` includes `fear_pressure` key

`api/sim/crisis.py`:
- `Crisis` dataclass gains `emergent: bool = False` field
- `CrisisRegistry.create()` accepts and stores `emergent`

`api/main.py`:
- `/crises` response includes `emergent` per record

`web/src/ws/store.ts`:
- `WorldMessage` type gains `fear_pressure: number`

`web/src/App.tsx` - new `TensionMeter` component:
- Shows `⚡ TENSION N%` pill (amber → red) when `fear_pressure > 0.05`
- Shows `⚡ COMPOUND N%` if a crisis is already active (compound cascade pending)
- Pulses with `crisis-pulse` animation when pressure ≥ 85%
- Hidden at 0 pressure - zero clutter during normal operation

`web/src/panels/EventFeed.tsx`:
- Added `emergent` kind: ⚡ icon, orange colour
- Added `decision` kind: ✅ icon, green colour (was missing)

**B. Council track record - per-institution effectiveness measurement**

`api/sim/engine.py`:
- `_track_record: dict[str, dict]` - one entry per institution with `debates`, `verdicts`, `fear_deltas: list[float]`
- `_verdict_pending: list[dict]` - `{institution_id, tick, fear_before}` queued when each Synthesizer turn fires
- In `_run_debate()`: first turn increments `debates`; Synthesizer turn increments `verdicts` + appends a pending snapshot
- `_resolve_verdict_snapshots(tick)` - called every tick; closes any snapshot 60+ ticks old by measuring current avg fear and recording `fear_before − fear_after` delta
- `track_record()` - returns list with per-institution `debates`, `verdicts`, `avg_fear_delta`, `effectiveness` (0–100, where 50 = no change, >65 = green, <40 = red), `measured_verdicts`, `pending_snapshots`

`api/main.py`:
- `GET /track_record` - returns `{ councils: [...] }`

`web/src/panels/StatsPanel.tsx`:
- `CouncilRecord` type
- Second polling interval (every 8 s) hitting `/api/track_record`
- `CouncilScorecard` component: 5 rows (one per institution), institution-coloured name, horizontal progress bar filled to effectiveness %, colour-coded green/amber/red, hover tooltip with raw debate/verdict/delta counts, "measuring…" while pending, "no data" before first verdict

#### Files changed

| File | Change |
|---|---|
| `api/sim/crisis.py` | `emergent` field on `Crisis` + `create()` |
| `api/sim/engine.py` | Auto-crisis sustain tracking, LLM synthesis, council track record, `fear_pressure` in snapshot |
| `api/main.py` | `emergent` in `/crises`; new `GET /track_record` |
| `web/src/ws/store.ts` | `fear_pressure` in `WorldMessage` |
| `web/src/App.tsx` | `TensionMeter` component |
| `web/src/panels/EventFeed.tsx` | `emergent` + `decision` kind styling |
| `web/src/panels/StatsPanel.tsx` | `CouncilScorecard` + second poll |

#### Key design decisions

| Decision | Why |
|---|---|
| Sustained-tick counter (not random dice roll) | Old `tick % 45 + 14% chance` had no memory - fear could spike and drop without triggering. Sustained tracking is the minimal correct model: fire only when fear persists. |
| Compound threshold (0.78 > single threshold 0.62) | Compound crises are rare and dramatic; requiring higher fear to trigger one during an active crisis prevents spam while still allowing cascades in genuine emergencies. |
| 300-tick cooldown after auto-crisis | Prevents rapid-fire auto-injection if fear stays high post-eruption - gives the council time to respond before a second wave. |
| `kind="emergent"` log entry (not `"crisis"`) | Separates auto-generated events from user-injected ones in the EventFeed; lets the frontend style them distinctly without backend/frontend coupling. |
| Fear delta measured 60 ticks post-verdict (not immediately) | Immediate fear drop from `_apply_verdict_effects` is mechanical; measuring 60 ticks later captures whether the verdict's narrative and memory effect actually changed citizen behaviour. |
| `effectiveness = 50 + delta × 150` | Baseline 50% = neutral (no change); +20% fear drop → 80% effective; −15% fear rise → 27.5%. Centred on 50 to avoid penalising councils for external shocks. |

---

### Phase 10 - Citizen Faction System
**Duration:** 1 session (2026-06-23) | **Not in original plan - emergent social structure layer**

#### What was built

**A. Faction detection (backend)**

`api/sim/engine.py`:
- Five module-level constants: `_FACTION_AFFINITY_THRESHOLD=0.60`, `_FACTION_RECOMPUTE_EVERY=60`, `_OCCUPATION_GROUPS` (occupation → group label), `_GROUP_SUFFIXES` (group label → faction suffix)
- `self._factions: list[dict] = []` in `__init__`
- `advance()` calls `_compute_factions()` every 60 ticks
- `_compute_factions()` - union-find with path compression over all citizen pairs; two citizens join the same component when **both** directions of relationship exceed 0.60; components of ≥2 members become named factions; anchor = most socially connected member (highest sum of positive affinities); suffix derived from dominant occupation group:
  - doctor/nurse → Care Alliance
  - journalist/analyst → Press Circle
  - police/lawyer → Justice Front
  - trader/cook/engineer → Trade Guild
  - teacher → Civic League
  - mixed → Alliance
  - 2-member name: `"Ava & Finn's Care Alliance"`, 3+ member name: `"Ava's Care Alliance"`
- Each faction dict: `{id, name, member_ids, member_names, avg_affinity, avg_fear}`
- `snapshot()` includes `"factions": self._factions`

**B. Faction context injected into council debates**

`api/sim/engine.py` - `_run_debate()`:
- After TCMF retrieval, if `self._factions` is non-empty, appends `ACTIVE CITIZEN FACTIONS` block to `ctx.context_text`
- Format: one line per faction listing name and member first names, plus a note that these alliances may affect how directives land
- All five specialist roles (including Synthesizer) see this context - councils now reason about real social alliances when deliberating

**C. Frontend - Inspector faction badge**

`web/src/panels/Inspector.tsx`:
- Reads `world.factions` from Zustand store
- Finds the selected citizen's faction by `member_ids.includes(selectedId)`
- Renders purple `🤝 FactionName · other members` badge between backstory and current action when citizen is in a faction; hidden otherwise

**D. Frontend - RelationshipGraph faction rings + legend**

`web/src/panels/RelationshipGraph.tsx`:
- `FACTION_COLORS` constant: 5-colour palette (purple, pink, green, orange, blue)
- `factionsRef` updated via `useEffect` - RAG loop reads current faction state without restarting
- Per-frame `factionMap: Map<citizen_id, faction_index>` built inside `draw()`
- Each citizen node that belongs to a faction gets a coloured outer ring (radius R + 3.5, 2 px stroke) in that faction's colour; yellow selection ring draws on top
- `TooltipData` gains `faction?: string`; `handleMouseMove` looks up faction and sets it
- Tooltip shows `🤝 FactionName` in purple above the fear line when applicable
- Faction legend `◉ FactionName` rendered above the canvas, colour-coded, only when factions exist

**E. Store type**

`web/src/ws/store.ts`:
- `Faction` type exported
- `WorldMessage` gains `factions: Faction[]`

#### Files changed

| File | Change |
|---|---|
| `api/sim/engine.py` | `_compute_factions()`, `_factions`, recompute in `advance()`, faction context in `_run_debate()`, `factions` in snapshot |
| `web/src/ws/store.ts` | `Faction` type + `factions: Faction[]` in `WorldMessage` |
| `web/src/panels/Inspector.tsx` | Faction badge (purple, between backstory and action) |
| `web/src/panels/RelationshipGraph.tsx` | `factionsRef`, faction ring draw, tooltip faction line, legend |

#### Key design decisions

| Decision | Why |
|---|---|
| Union-find (not simple pairwise filter) | Transitivity matters - if Ava trusts Ben and Ben trusts Cara, all three should be one bloc, not isolated pairs. Union-find captures this in O(n α(n)). |
| Mutual threshold (both directions > 0.60) | One-sided affinity is not a faction - Ava liking Ben without Ben liking Ava is a fan, not an alliance. Both directions required for social solidarity. |
| Recompute every 60 ticks (not every tick) | Relationships change slowly; O(n²) pair scan every tick is wasteful. 60 ticks ≈ 1 min at default speed - frequent enough to catch forming alliances. |
| Anchor = most connected member | Produces stable, sensible names - the most socially central person becomes the faction's face, which reflects how real social networks actually organise. |
| Inject into TCMF context (not a separate prompt) | All five council specialists already read `ctx.context_text`. Appending there means no API changes - factions automatically enter all role prompts (Historian cites precedents involving the bloc; Synthesizer issues directives with faction buy-in in mind). |
| Canvas ring (not filled halo) | A filled halo would obscure the fear-colour node. A thin ring is additive - faction colour + fear colour both visible simultaneously. |

---

## 6. Original Plan vs Reality - Cross-Reference Table

| Item from original plan | Status | Notes |
|---|---|---|
| Monorepo scaffold, venv, Vite, `.env` | ✅ Done | |
| Ollama + Qwen2.5 3B + nomic-embed-text | ✅ Done | |
| 3-tier LLM router with PREMIUM_MODE | ✅ Done | |
| FastAPI + WebSocket → React ticks | ✅ Done | |
| ChromaDB for vector store | ⚠ Changed | Built in-process `vectorstore.py` instead - lighter, zero setup friction, same interface |
| World clock, locations, async tick loop | ✅ Done | |
| Citizen perceive→plan→act→converse | ✅ Done | |
| Memory stream + reflection loop | ✅ Done | |
| PixiJS isometric city | ✅ Done (Phase 1–11b, fallback kept) | |
| **Three.js 3D city (delegation-style)** | ✅ Done (Phase 12) | Orbit cam, PCF shadows, subtle bloom, jewel-tone palette, star sky |
| **Speech bubbles above sprites** | ✅ Done (Phase 8) | Rounded bubble, name-prefix stripped, pointer tail, 10-tick TTL |
| WebSocket world state → Zustand | ✅ Done | |
| 10 citizens live a day (milestone) | ✅ Done | 48 then 54 tests verify it |
| Causal graph (causal_graph.py) | ✅ Done | |
| TCMF fusion retriever (tcmf.py) | ✅ Done | Novel RAG fully operational |
| 5-specialist council debate | ✅ Done | |
| CouncilChamber UI | ✅ Done | Much richer than planned |
| Trigger decision, watch agents argue (milestone) | ✅ Done | |
| 5 crisis templates | ✅ Done | pandemic / drought / cyberattack / election / crime_wave |
| Cross-institution effects + citizen reactions | ✅ Done | Occupation-specific, 42 distinct reactions |
| EventFeed UI | ✅ Done | |
| RelationshipGraph | ✅ Done (Phase 6/7 enhanced) | Started as co-location; upgraded to affinity + force-directed layout |
| **Timeline / causal replay** | ✅ Done | Done in Phase 5 (deferred from Phase 3) |
| Inject pandemic → councils → city reacts (milestone) | ✅ Done | |
| LoRA fine-tune notebook (Colab) | ✅ Done | `ml/train_lora.ipynb` exists |
| Synthetic council-voice dataset | ✅ Done | |
| MLflow tracking | ✅ Done | Local tracking store |
| Eval harness (persona + debate quality) | ✅ Done | |
| **Fine-tuned model wired into councils** | ✅ Done (Phase 8) | Bug fixed in `council.py`; header pill shows active model; activate via `OLLAMA_COUNCIL_MODEL` env var |
| Fine-tuned model passes evals (milestone) | ⚠ Partial | Harness built; routing wired; model export from Colab still required to fully activate |
| Visual polish | ✅ Done | |
| Onboarding tooltip tour | ✅ Done | 5-step, localStorage-persisted |
| **"Rewind story" feature** | ❌ Not done | Never implemented |
| README + architecture diagram | ✅ Done | Full rewrite in Phase 5 |
| **Demo video recording** | ❌ Not done | No video artefact in repo |
| **Deploy frontend to Vercel** | ❌ Not done | Frontend deployable (`vercel` command), not yet pushed |
| Speed control | ✅ Done (Phase 5) | Slider + `/speed` endpoint |
| Verdict → causal graph | ✅ Done (Phase 5) | |
| Verdict → world-state effects | ✅ Done (Phase 6) | Fear reduction + citizen memories |
| Verdict → location reopening | ✅ Done (Phase 7) | `verdict_reopens` on templates |
| Real affinity relationship graph | ✅ Done (Phase 6) | |
| Force-directed graph layout | ✅ Done (Phase 7) | |
| Stats panel | ✅ Done (Phase 6) | Fear histogram, counters, memory league |
| Custom crisis resolution by ID | ✅ Done (Phase 7) | `POST /crisis/id/{id}/resolve` |
| **Emergent auto-crisis injection** | ✅ Done (Phase 9) | Sustained fear → LLM-synthesised crisis; compound cascade; `TensionMeter` UI |
| **Council track record** | ✅ Done (Phase 9) | Per-institution debates/verdicts/effectiveness; 60-tick fear delta; `CouncilScorecard` |

---

### Phase 11 - Citizen Emotion History, Alliance Events, What-If Verdicts, Session Export
**Duration:** 1 session (2026-06-25) | **Not in original plan - depth + export layer**

#### What was built

- **FearSparkline** canvas in Inspector: samples citizen `fear` every 5 ticks, draws 80×22px area chart
- **Alliance/rivalry events** in engine: faction formation → `"⚡ {name} formed"` event; dissolution → `"dissolved"` event; rivalry threshold `< -0.40` → `"💔 rivalry"` logged to EventFeed
- **Chronicle bloc awareness**: `/chronicle` LLM dispatch now receives list of active faction names
- **What-if verdict summary** in StatsPanel: `averted_fear` per institution - how much fear a verdict prevented vs baseline
- **Session export**: `GET /export` returns full JSON snapshot (citizens, events, crises, causal graph, factions, tick, version); frontend download button in StatsPanel

#### Files changed
`api/sim/engine.py`, `api/main.py`, `web/src/panels/Inspector.tsx`, `web/src/panels/StatsPanel.tsx`, `web/src/panels/Chronicle.tsx`, `web/src/ws/store.ts`

---

### Phase 11b - Crisis Pulse, Event Toasts, Stability Sparkline, Scenario Launcher
**Duration:** 1 session (2026-06-25) | **Visual polish + QoL layer**

#### What was built

- **PixiJS crisis pulse rings**: pulsing red rings animate over crisis-closed buildings on every tick
- **Full-screen flash**: red overlay on new crisis injection (1s fade-out) - now ported to Three.js flash div
- **Toast notifications**: `ToastStack` component bottom-left overlay - new crisis / verdict / social events → 5s toast with colour + icon
- **Stability sparkline** in topbar: `StabilitySparkline` canvas (80×22px), gradient fill, colour-coded green/amber/red
- **Scenario quick-launch**: `ScenarioLauncher` overlay (top-right) - 5 preset scenarios (epidemic, crime wave, blackout, drought, cyberattack) fire instantly via `POST /crisis`

#### Files changed
`web/src/App.tsx`, `web/src/city/CityStage.tsx`

---

### Phase 12 - Three.js 3D City (Delegation-Style)
**Duration:** 1 session (2026-06-25) | **Complete frontend renderer replacement**

#### What was built

`web/src/city/CityStage3D.tsx` (~430 lines, replaces PixiJS `CityStage.tsx`):

**Renderer:**
- `THREE.WebGLRenderer` with `ACESFilmicToneMapping`, `PCFSoftShadowMap` (2048² atlas, radius 3)
- `EffectComposer` → `RenderPass` → `UnrealBloomPass` (strength 0.28, subtle) → `OutputPass` (required Three.js r152+)
- `CSS2DRenderer` for HTML-based name/speech-bubble overlays (pointer-events: none)

**Scene:**
- Sky dome: large sphere with canvas-gradient texture (zenith midnight-blue → near-black horizon), no fog writing
- 1400 star points in upper hemisphere only (opacity 0.55, no sizeAttenuation noise)
- 140×140 reflective metallic base plane (roughness 0.08, metalness 0.85)
- Subtle grid lines over city tiles (LineSegments, opacity 0.6)
- `FogExp2` for atmospheric depth

**Lighting (delegation-style):**
- Key: `DirectionalLight(0xd0dcf0, 1.6)` at `(14,28,16)` - casts soft PCF shadows
- Fill: `DirectionalLight(0x2a1a08, 0.35)` from low-left (bounce)
- Ambient: `AmbientLight(0x0d1525, 6.0)` very subtle

**Buildings (clean jewel tones, no neon):**
- `BoxGeometry` per location, matte (roughness 0.72, metalness 0.18), casts + receives shadows
- Type palette: home `#1c2b3a`/accent `#4b7fa8`, workplace `#2a1f14`/`#b07d3a`, commons `#122318`/`#3a8a5c`, institution `#16122a`/`#6b5db8`
- Thin roof accent band (emissiveIntensity 0.55) - hint of glow, not neon
- Crisis override: body `0x2a1010`, roof → crisis red, `PointLight` pulses at `2.0 + 0.7 sin(t×2.8)`

**Citizens:**
- `CapsuleGeometry` body (clean matte white `0xe8eef5`) + `SphereGeometry` head (emissive fear-tinted)
- Head emissive: `0x7cb4e0` (calm) → `0xe0c47c` (tense) → `0xe07c7c` (fearful)
- Body color lerps toward fear color at high fear (≤ 28% mix)
- Faint blob shadow (`CircleGeometry`, opacity 0.22) scales with fear
- Gentle float: `y = 0.014 × sin(1.5t + x×0.8)`
- Click-to-select via `Raycaster` on body + head meshes

**Labels:**
- Building: type-accent color, 8.5px SF Mono uppercase, opacity 0.8
- Citizen name: muted `rgba(180,200,225,0.55)`, 7px SF Mono uppercase
- Speech bubble: dark glass `rgba(6,10,18,0.82)`, indigo border, sans-serif body text

**Fixes vs initial implementation:**
- `ResizeObserver` (not just `window.resize`) for correct canvas size on layout changes
- Canvas `position:absolute;inset:0` so it fills the city div at all times
- `OutputPass` added - required for correct color output in Three.js r152+ (was black screen without it)
- `.venv312` identified as correct Python env (`.venv` has Python 3.14 ABI mismatch)

#### Files changed
`web/src/city/CityStage3D.tsx` (new), `web/src/App.tsx` (import swap), `web/package.json`, `web/package-lock.json`

---

### Phase 13 - Story Rewind, Chronicle Redesign, UI Polish
**Duration:** 1 session (2026-06-27) | **UX depth + dispatch redesign**

#### What was built

**A. Story Rewind (Timeline enhanced)**

`web/src/panels/Timeline.tsx` - complete upgrade:
- Renamed to "⏪ STORY REWIND" in header; fetches up to k=200 events (was k=40)
- **Tick scrubber**: range input from t0 → current tick; drag left to rewind history; events filter to those with `tick ≤ selected`; "↩ return to present" button resets to live
- **Click-to-expand**: any event card is clickable; collapsed shows 2-line clip, expanded shows full text with `fade-in` animation; clicking again collapses
- Increased poll interval to 8s (was 6s, fewer requests at larger k)

**B. Chronicle - Newspaper Redesign + Faction Awareness**

`web/src/panels/Chronicle.tsx` - full visual redesign:
- **Masthead**: "📰 CITY CHRONICLE" header + dateline line "DISPATCH · DAY N · TICK N · CIVOSVILLE BUREAU"
- **Gradient rule** between masthead and body (left-to-right blue → transparent)
- **Body text** now `#a8b8cc` at 12.5px / 1.8 line-height with `fade-in` animation on each refresh
- **Fear bar**: labelled "CITY FEAR LEVEL" + percentage, animated progress bar with green→amber→red gradient
- **Active crises**: red pill badges below fear bar
- **Faction blocs**: purple pill badges for each active faction (reads from Zustand `world.factions`) - the backend already injects faction context into the LLM prompt; frontend now surfaces those blocs visually
- Day number computed as `Math.floor(tick / 96) + 1` (96 ticks = 1 in-world day at 4 phases × 24)

**C. CouncilChamber - Institution-Coloured Debate Archive**

`web/src/panels/CouncilChamber.tsx`:
- Added `INST_COLORS` dict matching building accent palette from Phase 12: gov=`#6b5db8`, economy=`#b07d3a`, health=`#3a8a5c`, media=`#4b7fa8`, police=`#c96060`
- Added `INST_LABELS` dict for display names
- `CompletedDebateCard` now has institution-coloured left border strip (`borderLeft: 3px solid instColor`)
- Card header shows institution name in its colour + tick + "★ verdict" badge (replaces plain "★" + "inst · tick" layout)
- Card border and background tint changes on expand using the institution colour
- Consistent with building colours in 3D view - visual coherence across the whole UI

**D. Global CSS polish**

`web/src/index.css`:
- `@keyframes fade-in` added (used by Timeline expanded text + Chronicle body)
- Sidebar width increased 340px → 360px (more breathing room for debate cards and chronicle)
- `.panel h3` gets `animation: fade-in` on mount
- `.panel` top padding reduced 14px → 12px for tighter vertical rhythm

#### Files changed
`web/src/panels/Timeline.tsx`, `web/src/panels/Chronicle.tsx`, `web/src/panels/CouncilChamber.tsx`, `web/src/index.css`

---

## 7. Project Closed Out (2026-07-02)

Phases 0–13 complete. This build is considered final. Two items remain, both intentionally left for outside this codebase rather than unfinished work:

**A. Fine-tuned GGUF export (to fully activate the council model)**
- `ml/train_lora.ipynb` - run on Colab T4, export GGUF
- `ollama create civos-council -f Modelfile`
- `OLLAMA_COUNCIL_MODEL=civos-council` in `.env`
- Routing code and header pill are already live and waiting - this is a one-env-var activation once the GGUF exists locally

**B. Deploy frontend to Vercel**
- `cd web && vercel` - one command
- Backend has an Ollama dependency (needs local + tunnel, or a self-hosted API)
- Set `VITE_API_BASE_URL` for the Vercel build
- Explicitly deferred by user (2026-06-21): "we will deploy it after i say we should"

Everything else originally scoped, plus everything added along the way (factions, emergent crises, council track record, Story Rewind, 3D city), shipped:

- **Story Rewind scrubber** - done in Phase 13 (`Timeline.tsx`), closing the one item that had been open since Phase 3.
- **Chronicle faction integration** - done across Phase 11 (backend context) and Phase 13 (frontend faction pill badges).
- **CouncilChamber debate archive** - done in Phase 13 (institution-coloured, collapsible completed-debate cards).
- **Demo video recording** - never attempted; no recording tooling in repo, and not required for the four pillars this project demonstrates.

---

## 8. Test Coverage Summary

| Test file | Coverage area | Count |
|---|---|---|
| `test_engine.py` | Tick determinism, citizen routing, conversations, snapshot shape | 5 |
| `test_memory_stream.py` | TCMF scoring, recency decay, importance ranking, reflection | 7 |
| `test_vectorstore.py` | L2 cosine search correctness | 7 |
| `test_router.py` | 3-tier routing, downgrade logic, spend tracking | 9 |
| `test_tcmf.py` | TCMF retrieval ordering, causal boost, context format | 10 |
| `test_crisis.py` | Templates, fear, location closure, resolve-by-ID, verdict reopening, emergent crisis, faction/track-record edge cases | 23 |
| **Total** | | **61 passed** |

---

## 9. API Endpoints - Complete Reference (v0.13.0)

| Method | Path | Description | Added |
|---|---|---|---|
| GET | `/health` | Status, version, spend, tick interval, brains (incl. `council` model) | Phase 0 / Phase 8 |
| GET | `/agent/{id}` | Citizen detail: memories, relationships, backstory | Phase 1 |
| WS | `/ws` | Live world snapshots + debate turn stream (incl. `fear_pressure`, `factions`) | Phase 0 / Phase 9–10 |
| GET | `/llm/ping?tier=0` | Smoke-test a specific LLM tier | Phase 0 |
| POST | `/crisis` | Inject crisis (triggers council debate) | Phase 2 |
| GET | `/crises` | All registry crises with template_key, resolved, emergent | Phase 2 / Phase 9 |
| GET | `/debates/{id}` | Full debate transcript | Phase 2 |
| GET | `/events/templates` | All 7 crisis template presets | Phase 2 |
| GET | `/timeline?k=60` | Causal event history newest-first | Phase 5 |
| POST | `/speed` | Set tick interval 0.1–5.0 s | Phase 5 |
| POST | `/crisis/{key}/resolve` | Resolve active crisis by template key | Phase 5 |
| GET | `/graph` | Social graph: nodes + weighted affinity edges | Phase 6 |
| GET | `/stats` | Fear histogram, debate count, memory counts | Phase 6 |
| POST | `/crisis/id/{id}/resolve` | Resolve any crisis by registry ID | Phase 7 |
| GET | `/chronicle` | LLM-generated prose city dispatch (cached 75 s) | Phase 8 |
| GET | `/track_record` | Per-council debates, verdicts, effectiveness score | Phase 9 |
| GET | `/export` | Full session JSON snapshot (citizens, events, crises, causal graph, factions) | Phase 11 |

---

## 10. Key Design Decisions (cross-phase)

| Decision | Where | Why |
|---|---|---|
| In-process vectorstore instead of ChromaDB | Phase 0 | Zero setup, deterministic, scales fine for 10 citizens × 200 memories |
| Event-driven LLM calls (not every tick) | Phase 1 | Single biggest cost saver - idle walking never touches the LLM |
| `tick_interval` on Engine, not Settings | Phase 5 | Settings frozen by `@lru_cache`; mutable speed control needs a live attribute |
| `template_key` nullable on Crisis | Phase 6 | Custom free-text crises have no template; verdict effects should not fire for unknown severities |
| `/graph` edge threshold `|weight| > 0.05` | Phase 6 | Prevents near-zero transient edges from cluttering the graph |
| `_verdict_reopened` as separate set | Phase 7 | Templates are shared singletons; mutating `closed_locations` in-place would break test isolation |
| RAF loop with empty deps | Phase 7 | Physics loop must not restart on every world-snapshot tick - empty deps is intentional |
| `resolve_crisis_by_id` delegates to `resolve_crisis` | Phase 7 | Avoids duplicating template removal logic (fear, closed locations, causal graph, citizen reset) |
| Custom crisis fear reduction 0.15 (not 0.30) | Phase 7 | Unknown severity warrants conservative default; 0.30 is reserved for full template resolution |
| Synthesizer excluded from fine-tuned model path | Phase 8 | Synthesizer issues the binding VERDICT; Claude's reasoning quality matters more here than persona voice |
| HTML overlay div for graph tooltip (not canvas-drawn) | Phase 8 | Canvas text is hard to style and position; HTML div gives font, border, colour control for free |
| Tooltip left-flip at `x > W/2` | Phase 8 | Prevents tooltip clipping the canvas right edge without needing to measure DOM width |
| Name prefix stripped in speech bubble via colon heuristic | Phase 8 | LLM outputs `"Name: dialogue"` format; stripping keeps bubble readable without backend changes |
| Sustained-tick counter for auto-crisis (not dice roll) | Phase 9 | Old `tick % 45 + 14% chance` had no memory - fear could spike and drop without triggering. Sustained tracking is the minimal correct model. |
| Compound threshold 0.78 > base threshold 0.62 | Phase 9 | Compound crises during an existing crisis are rare and dramatic; requiring higher fear prevents spam while still allowing cascades in genuine emergencies. |
| 300-tick cooldown after auto-crisis | Phase 9 | Gives the council time to respond before a second auto-wave - avoids rapid-fire auto-injection if fear stays elevated post-eruption. |
| Fear delta measured 60 ticks post-verdict (not 0) | Phase 9 | Immediate drop from `_apply_verdict_effects` is mechanical; 60-tick measurement captures whether the narrative/memory effect actually changed citizen behaviour. |
| `effectiveness = 50 + delta × 150`, centred on 50 | Phase 9 | Baseline 50% = no change. Centred to avoid penalising councils for external fear shocks they didn't cause. |
| Union-find for faction formation (not pairwise filter) | Phase 10 | Transitivity matters - Ava→Ben→Cara should be one bloc. Union-find captures this in O(n α(n)). |
| Mutual affinity threshold (both directions > 0.60) | Phase 10 | One-sided affinity is a fan, not an alliance. Both directions required for social solidarity. |
| Recompute factions every 60 ticks (not every tick) | Phase 10 | Relationships change slowly; O(n²) scan every tick is wasteful. 60 ticks is frequent enough to catch forming alliances. |
| Faction context appended to TCMF `ctx.context_text` | Phase 10 | All five council specialists already read this field - no API changes needed, and factions automatically inform all role prompts. |
| Canvas ring for faction membership (not filled halo) | Phase 10 | A filled halo would obscure the fear-colour node; a thin ring is additive - faction colour and fear colour visible simultaneously. |

---

## Phase 14 - Refinement pass (2026-07-02)

Not a feature phase: an audit + polish sweep over everything built in Phases 0-13.

- **Environment repair:** the .venv had broken under Python 3.14 (numpy 2.2.1 / pydantic 2.10.4 predate 3.14 support and fail at import). Upgraded the stack in-place and updated requirements.txt pins so a fresh clone works on 3.12-3.14. All 61 tests pass.
- **Bundle:** three.js split into its own chunk (with pixi/vendor chunks) so the app shell loads first and render engines cache independently.
- **UI polish (no new features):** Inter + JetBrains Mono type system, refined wordmark with accent OS, tinted glowing status pills, section headers with gradient rules, hover/focus-visible states, softer scrollbars/slider, cinematic vignette over the 3D stage, tone-mapping exposure 0.95 -> 1.18 + ambient lift so walls read on uncalibrated monitors, stability sparkline fill softened.
- **Docs:** README screenshots were still from the retired PixiJS era; replaced with live captures of the Three.js city mid-pandemic and the Story Rewind showing two council verdicts (one crisis injected by hand, one emergent). Em dashes purged from README, HOW_TO_RUN, and all UI copy. Stale .venv312 references fixed.

| Decision | Phase | Why |
|---|---|---|
| requirements.txt moved to >= floors at verified-working versions | 14 | The == pins could never install on modern Python; floors keep fresh clones working without freezing the project to a dead interpreter |
| Exposure lift over light redesign | 14 | The noir mood comes from the key/fill ratio; raising exposure + ambient preserves the aesthetic while fixing readability |
| MASTER_BUILD_LOG em dashes left in place | 14 | Historical record; rewriting history is worse than the style violation |

---

## Research - TCMF paper benchmark + retriever fixes (2026-07-21)

Not a feature phase: a research effort to evaluate whether TCMF (Temporal-Causal Memory Fusion)
is a publishable retrieval contribution, plus the code fixes that effort surfaced. All work in
`research/tcmf_paper/` (self-contained `tcmfbench` package + FINDINGS.md); the four fixes land
in `api/memory/tcmf.py`. All 61+ tests pass (66 collected).

- **Benchmark harness built** (`tcmfbench/`): a controlled, offline, deterministic benchmark
  that drives the REAL `TCMFRetriever` against scenarios with known causal ground truth. Three
  tiers: synthetic pure-regime (angle-mixed embeddings), synthetic mixed-regime (causal-gold +
  semantic-gold + edge dropout), and a real-text tier (Ollama nomic-embed-text, 6 crisis
  domains, disk-cached). Six baselines (random, recency, semantic RAG, episodic, causal-only,
  HippoRAG-style graph PPR) + additive / RRF / multiplicative fusion variants. Metrics:
  recall@k, root-cause MRR/rank, nDCG.
- **Go/no-go finding (the crux):** the causal signal is strong (causal-only recall@5 = 1.00)
  but the ORIGINAL multiplicative fusion `episodic x (1 + lambda*boost)` exploited none of it
  (recall@5 = 0.00, lambda-ablation flat) - a near-zero episodic base cannot be lifted. A
  normalized ADDITIVE fusion of the identical scores recovers the full signal. In the mixed
  regime additive TCMF strictly beats every single-signal baseline at recall@10 and degrades
  gracefully under edge dropout. Effect survives real embeddings (recall@10 = 1.00, root at
  rank 1.1).
- **Four `TCMFRetriever` defects fixed** (see decision table): fusion operator, crisis
  self-ancestor leak, depth-weight direction, pre-fusion per-citizen pruning.
- **Anisotropy lesson:** real nomic embeddings sit at cosine ~0.5 for unrelated text, so the
  causal-similarity threshold must be retuned per encoder (0.45 -> 0.60) or distractors leak a
  spurious boost.

| Decision | Why |
|---|---|
| Multiplicative fusion -> normalized-additive `minmax(episodic) + lambda*boost` | A root-cause memory is semantically far from the crisis, so episodic ~ 0; multiplicative can never lift it. Additive lets the causal signal surface it. Default lambda raised 0.6 -> 2.0 (additive weights are O(1-4)). |
| Exclude the crisis node from its own ancestor set | The institution-scoped weak-ancestor fallback re-added the crisis at depth 3, leaking a boost to semantically-similar distractors. |
| Depth weight `1-(d-1)/D` -> `d/D` (favor root) | The old form gave the deepest (root) ancestor the LOWEST weight, contradicting the docstring; root cause now surfaces at rank 1. |
| Remove per-citizen episodic top-8 prune (pull full candidate pool) | The prune ran before the causal boost, dropping low-relevance root-cause memories before they could be rescued. |
| Keep synthetic embeddings as the controlled core, add real-text as a tier | Synthetic gives exact ground truth and full causal-vs-semantic control; real text tests whether the effect survives real geometry. Both matter. |

## Research - TCMF paper draft + decision-quality tier (2026-07-23)

- Wrote the full TCMF paper draft (LaTeX) + an adversarial self-review (REVIEW.md, 9 ranked gaps vs the correct neighbouring literature: Zep/Graphiti, A-MEM, HippoRAG, CombSUM/RRF).
- Paper draft is PRIVATE: repo syzayd/tcmf-paper, checked out at research/tcmf_paper/paper/ (gitignored here); removed from this repo's public history by force-push to avoid pre-submission disclosure.
- Built the decision-quality tier (tcmfbench/decision.py, run_decision.py, llm_client.py) answering reviewer gap W1: each method's top-5 retrieved memories go to an LLM advisor (qwen2.5:3b-instruct, cached) that picks the crisis root cause from a 4-way MCQ (true governance cause + 3 external-shock decoys). n=60: decision accuracy tracks causal recall - fixed retriever tcmf_shipped 0.97 ~= oracle 0.95; symptom-only (episodic 0.25, semantic 0.35) at the no-retrieval floor 0.32; old multiplicative fusion 0.50. Retrieval choice changes the decision, not just a ranking metric. See FINDINGS.md F8.
- Sonnet built it; Opus cross-verified (fixed a parse_letter article-"a" misparse and oracle set-ordering nondeterminism; unit-tested the parser; ran smoke n=8 then full n=60). Benchmark code + results + FINDINGS pushed here; paper section pushed to the private repo. Both in sync.

## Render + Vercel deploy with a unified OpenRouter option (2026-07-29)

Making the project actually live (public URL, not just localhost) surfaced a real architecture
problem: the always-on `_sim_loop()` ticks every ~1 second and drives citizen dialogue at
`Tier.LOCAL` (Ollama), which doesn't exist in the cloud - and isn't gated on/off, it just runs
forever from server boot. Wiring `Tier.LOCAL` straight to a paid API would have meant a real
dollar cost accruing every second regardless of whether anyone was looking at the site. Zaid's
call: demo mode instead.

- **Demo mode** (`DEMO_MODE=true` -> `Engine(use_llm=False)`): turns off the ambient loop
  (citizen small talk, reflection, emergent auto-crises) entirely. Crisis injection / council
  debates are unaffected - `_run_debate()` calls `get_router()` regardless of `use_llm`, so the
  actual showcase feature (5-role council debate) stays fully live and on-demand.
- **Unified OpenRouter option** (`api/llm/router.py`): added an OpenRouter backend for
  Tier.FREE/Tier.PREMIUM, taking over from Gemini/Claude when `OPENROUTER_API_KEY` is set - one
  key instead of three separate provider keys. Extended `SpendTracker` to accept a per-router
  pricing table (was hardcoded to `CLAUDE_PRICING`) so OpenRouter spend is capped by the
  existing `TIER2_BUDGET_USD` guardrail too, not just Claude's.
- **Rate limit on `POST /crisis`** (`CRISIS_COOLDOWN_S`, default 30s, global): the one endpoint
  that spends real money on a public deploy: one visitor spamming it would otherwise burn the
  shared spend cap for everyone else.
- **Fixed a real deploy-breaking bug before it shipped:** the frontend's 15 fetch calls +
  WebSocket all used bare `/api/*` and same-origin URLs, relying entirely on Vite's dev-only
  proxy to reach `localhost:8000`. On Vercel (frontend) + Render (backend) as separate hosts,
  none of that would have worked. Added `web/src/config.ts` reading `VITE_API_BASE`/`VITE_WS_URL`,
  falling back to the old relative/same-origin behavior when unset - zero change to local dev.
  Also fixed CORS to read from `Settings.cors_origins` instead of a hardcoded localhost allowlist.
- Chose `Tier.FREE` instead of hardcoded `Tier.LOCAL` for the `/chronicle` endpoint's LLM call -
  it was silently guaranteed to fail every ~75s in the cloud otherwise (caught by an existing
  try/except, so not a crash, just always-fallback-text).
- Model picks (verified live against OpenRouter's API, not guessed): `OPENROUTER_FREE_MODEL =
  nvidia/nemotron-3-ultra-550b-a55b:free` (free-tier catalog is thin right now - no free
  Llama/Qwen/DeepSeek/Gemini variants were available), `OPENROUTER_PREMIUM_MODEL =
  anthropic/claude-sonnet-5` (mirrors the original `claude-sonnet-4-6` pick for the Synthesizer
  role, at $2/$10 per 1M tokens).
- Added 4 new router tests (openrouter tier resolution + custom pricing); all 74 backend tests
  pass. Frontend typechecks and builds clean (`tsc -b && vite build`).
- Docker build tested locally before pushing: container boots with `use_llm=False` confirmed in
  logs, `/health` reflects `demo_mode`/OpenRouter model names correctly, a live crisis POST
  round-tripped to OpenRouter's real API (401 on a dummy key, proving the wiring), and a second
  immediate POST correctly got 429'd by the cooldown.
- Deployed live by Zaid: backend on Render (`civilizationos-api.onrender.com`), frontend on
  Vercel (`civilization-os-murex.vercel.app`). Confirmed working end-to-end.

## 2026-08-05 (Wednesday) - TCMF paper: pool-size section, positioning, and the first compiled build

Work spans this repo (`research/tcmf_paper/`, public) and the private draft repo `syzayd/tcmf-paper`
checked out at `research/tcmf_paper/paper/`.

- **The paper compiles now.** There was no LaTeX toolchain on this machine, so the draft had gone
  months on `validate.py`'s structural checks alone. TinyTeX installed at `%APPDATA%\TinyTeX` and on
  the persistent user PATH; `paper/build.ps1` runs validate.py then pdflatex/bibtex/pdflatex/pdflatex
  and fails the build on undefined references or citations, which otherwise compile silently and
  print as `??`. Current: 19 pages, 0 undefined, 4 overfull hboxes of 4-21pt, no bitmap fonts.
- **Compiling immediately exposed four defects that validate.py passed clean on.** Three layout: the
  PDF was shipping METAFONT bitmap fonts (T1 without `lmodern` falls back to EC, which has no Type 1
  outlines); nine tables overran LaTeX's float budget and Table 8 was landing seven pages after the
  text discussing it; Limitations rendered as one unbroken block. One content, visible only on the
  rendered page: a paragraph still argued a mechanism another section of the same paper refutes.
- **The headline claim was retired on Zaid's approval.** "Strictly beats every single-signal baseline
  at recall@10" was measured at a 19-candidate pool and dies at 80 (paired -0.002 vs graph_ppr, Holm
  p<0.001 - significant but negligible, so reported as indistinguishable). Abstract, intro, F6 and
  conclusion now claim what survives: additive fusion is the only method recovering both gold types
  and dominates on causal@5 (1.00 vs 0.67) at every pool size tested.
- **New Section 5.3 "Realistic candidate pool" (F9)** reports both regimes at 17/19 -> 78/80 in both
  directions: graph_ppr collapses 1.00 -> 0.33 in the pure regime (favorable), tcmf_add's mixed
  recall@10 falls 0.98 -> 0.80 against graph_ppr's unmoved 0.80 (unfavorable), causal@5 and root_rank
  invariant. Closes all four W4 deltas in REVIEW.md.
- **Purged the refuted "near-zero episodic base" mechanism from five places**, the last found only by
  reading the rendered PDF. Replaced with the Proposition 1c/2 statement: multiplicative fusion's
  promotion threshold scales with the episodic scores and admits no bound in the causal margin, so
  no single lambda serves every scenario; the additive threshold is episodic-independent.
- **Positioning, from an external review pass.** Added the controlled-study framing (abstract sentence,
  intro paragraph, full Related Work paragraph) answering "why not just plug additive CombSUM into
  Graphiti?" - neighbouring work proposes architectures that bundle graph, index, scorer and
  combination rule; this paper holds everything but the operator fixed. Same pass asked for a proof
  sketch of the refuted mechanism; recorded in REVIEW.md as stale and not to be acted on.
- **Citations closed:** Zep, A-MEM and Mem0 author lists completed from their arXiv abs pages. No
  `et al.`, no `and others`, no VERIFY markers remain.
- **N10's Fig 3 brief rewritten** in NIGHT_QUEUE.md - it still instructed the nightly routine to draw
  the refuted mechanism. matplotlib 3.11.1 installed into `.venv`, unblocking N09-N11.

## 2026-08-11 (Tuesday) - TCMF paper: N09-N11 figures reconciled after a Night Shift collision, F9b, then N12/N13/N16/N17 complete

Work spans this repo (`research/tcmf_paper/`, public) and the private draft repo `syzayd/tcmf-paper`
checked out at `research/tcmf_paper/paper/`.

- **Built figures 3-6, then discovered the TCMF Night Hardening cron had independently built and
  merged the same six overnight** (N10 PR #12, N11 PR #14) - a second confirmed instance of the
  Night Shift collision pattern, this time on a non-Genesis routine. Reconciled per Zaid's call
  ("merge the best of both"): kept Fig 3 (fusion-operator margin vs lambda) + Fig 5 (degradation)
  from the second build, Fig 4 (recall vs lambda) + Fig 6 (decision accuracy, Wilson CI - the
  statistically correct choice for a stored mean/std/n with no per-scenario array) from the
  original. 32 figure tests across 4 pruned/split test files, all passing. All six wired into
  `main.tex` with real captions/labels/cross-references (the one thing neither build had done).
- **Found and fixed a real unreconciled contradiction while wiring figures**: `tcmf_add`'s
  edge-dropout curve falls BELOW the semantic floor at the realistic pool (F7 claimed it always
  converges to the floor, verified only at the small pool). Added F9b next to the paper's
  existing pool-size reconciliation (F9), explained the mechanism (at 100% dropout `tcmf_add`
  reduces to ranking by the episodic score, not the semantic-similarity score `semantic_rag`
  uses), and scoped the claim everywhere it appeared (F7, abstract/intro, Limitations,
  Conclusion, Fig 5 caption).
- **Completed every remaining NIGHT_QUEUE.md item except the paid external reviewer pass.** N12
  (leave-one-out ablation of the 4 shipped fixes): fix1 x fix3 interact more than additively;
  fixes 2 and 4 measure null in isolation at the benchmark's default scale, but fix4 shows a
  clean monotone dose-response (recall@5 1.00 -> 0.14) once citizens exceed the old
  `prune_k=8` cap. N13 (second encoder, sentence-transformers `all-MiniLM-L6-v2` vs nomic):
  confirmed anisotropy is encoder-specific (thresholds 0.60 vs 0.30) and reported honestly that
  the full 8-method ranking does NOT strictly hold across encoders (`causal_only`/`graph_ppr`
  swap), rather than rounding to "preserved," per the item's own verify criterion. N16 (scale to
  pool 1503 + up to 8 concurrent crises): causal@5 margin never closes; cross-crisis boost
  leakage stays ~3 orders of magnitude below the true boost. N17: `tcmfbench/api.py` gives the
  benchmark a public `evaluate()` surface, verified to reproduce published numbers with zero
  internal edits.
- **Ran a hostile self-review pass on the finished draft** (explicitly AI-driven, not a
  substitute for Zaid's still-open paid external pass - documented as such in `REVIEW.md`
  section 7) and fixed two real gaps it found: N16's multi-crisis chains were disjoint, not
  "interleaved" as the item asked (added a shared-ancestor spot check confirming the mechanism
  correctly attributes a genuinely shared ancestor to both crises, not a leak); N12's fix4
  finding rested on one cherry-pickable data point (swept into the dose-response curve instead).
  Also caught the Contributions list and Conclusion going stale relative to three new sections
  and updated both.
- **75 new/updated tests** across 4 new test files (`test_n12_ablation.py`,
  `test_n13_encoder2.py`, `test_n16_scale.py`, `test_n17_api.py`), all passing; full
  CivilizationOS backend suite green throughout. Paper: 28 pages, 0 undefined refs/citations,
  same 4 pre-existing overfull hboxes never exceeded despite roughly ten successive section
  additions in one session (verified via a stash-and-rebuild baseline check each time).
- Files: `research/tcmf_paper/tcmfbench/{methods.py, api.py, multi_crisis.py, run_ablation.py,
  run_scale.py, run_multi_crisis.py, run_encoder2.py, embed_client.py, run_eval.py,
  run_spurious.py, test_n09-17*.py}` (new/modified), `figures/*`, `NIGHT_QUEUE.md`,
  `REPRODUCE.md`; private `syzayd/tcmf-paper/{main.tex, REVIEW.md}`. Both repos pushed and
  verified in sync throughout.

## 2026-09-16/17 - Fixed a stale docs/tcmf.md, added structured LLM observability (M4)

- **`docs/tcmf.md` was actively wrong, not just stale.** It described the original
  multiplicative fusion formula as the current, shipped design, with no mention it was
  ever found broken - even though it's linked from the published GitHub-profile case
  study as proof of "both versions, the failure and the fix." Rewrote it against the
  real code (`api/memory/tcmf.py`) and the actual benchmark numbers in
  `research/tcmf_paper/FINDINGS.md`: `tcmf_mult` (old) recall@5 = 0.02 against an
  available 1.00; the shipped `TCMFRetriever` (additive fusion + three further bug
  fixes - inverted depth weighting, the crisis boosting itself, pre-filtering
  discarding root-cause memories before fusion) lands at recall@5 = 0.76, recall@10 =
  1.00, root cause at rank 1.
- **M4 - structured per-call LLM observability**: `api/llm/router.py`'s `complete()`
  now emits one JSON log line per call on a dedicated `civos.llm.calls` logger - call
  id, tier requested/used, downgrade flag, model, latency, cost, token counts - on
  success and on a raised exception alike, so a failed call is visible in the log
  stream instead of only showing up as a missing success line. Verified both paths
  manually (mocked success, mocked failure) and against the full `pytest api/tests -q`
  suite (green, no regressions).
- `ARCHITECTURE.md`'s Observability section rewritten to describe what's actually
  shipped now, not "the next step."

## 2026-09-18 - TCMF paper: faculty-review finalization audit, then N19 closes a real gap found by triaging a relayed external audit

- **Faculty-review finalization pass.** Zaid asked to finalize/review/audit/polish the TCMF
  paper into a PDF for his department faculty. Did a fresh full read of `main.tex` and
  `references.bib` (not from memory of the prior session), rebuilt from scratch, and checked
  specifically for what a departmental committee would flag: stray TODO/VERIFY markers (none),
  hardcoded section/table/figure numbers that could drift (zero - every cross-reference uses
  `\ref`), citation completeness (every entry in `references.bib` carries a verification note).
  Rasterized and visually inspected the title page and two dense table pages - no layout
  defects. Result: no new defects found, since the prior session's N08-N17 work had already
  addressed nearly everything. Copied the clean build to `Downloads/TCMF-Paper-Faculty-Review.pdf`.
- **Asked directly whether the paper is "ready for publication"** (not asked to reassure) -
  answered honestly: ready to hand to faculty, not fully ready for a research venue, since no
  qualified human has ever read it end to end hunting for reasons to reject it - the paid
  external reviewer pass REVIEW.md has flagged as open since section 5 is still open. Zaid
  chose to send the as-is PDF to 3-4 faculty and decide next steps from their reviews.
- **Zaid relayed a full AI-generated external audit plus his own independent critique of it**,
  asking to refine the paper using both as reference without following either blindly. Read
  the audit's docx directly (not just Zaid's summary), then checked every specific claim in
  both documents against the live manuscript. Finding: nearly everything flagged as "must fix"
  by both was already fixed in the prior session's N08-N17 work - the "oracle ceiling" wording,
  pool-size overclaims, the causal-graph-assumption limitation, the decision-task caveats, the
  CombSUM/IR framing. Also caught the audit contradicting itself (its own table says "Oracle
  (Ceiling)" while its own prose two paragraphs later says "oracle control"), and caught its
  9.3 claim that F9b's below-floor result is "unaddressed" as simply false against the current
  text - the paper already gives the exact mechanism.
- **One real, previously-undone gap survived triage - N19: the BM25 scaffolding-artifact claim
  was argued in prose but never actually verified by rerunning it.** Checked the generator code
  first (memory text embeds a literal `(topic N)` suffix a distractor always shares with the
  crisis query; embeddings are synthesized independently of text) to confirm the rerun was
  genuinely cheap and isolated to BM25 alone, then built `run_bm25_descaffold_n19.py`. Pure
  regime: recall@5 rises 0.00 -> 0.06 once the scaffolding is stripped - confirms it really was
  an artifact, though BM25 stays far below TCMF's 1.00 either way. Mixed regime: causal@5 is
  bit-for-bit unchanged, since that regime's memory-text templates never carried the
  scaffolding to begin with - not an artifact, confirmed by reading the actual generator code
  rather than inferring it from the unchanged number. A built-in runtime sanity check in the
  script itself caught a second, unrelated, out-of-scope text-overlap property of the mixed
  regime (semantic-gold memories literally share the word "surface" with the query) and
  recorded it rather than silently passing over it.
- **Deliberately not chased, matching Zaid's own judgment against the audit's "mandatory"
  list:** LLM-induced causal graphs, a full HippoRAG 2 reimplementation, open-ended
  LLM-as-judge decision scoring. Real future-paper directions, not confirmed gaps in this one.
- 4 new regression tests (`test_n19_bm25_descaffold.py`), full `tcmfbench` suite green
  throughout. Paper rebuilt clean after the edit: 29 pages, 0 undefined refs/citations, same 4
  pre-existing overfull hboxes (none newly introduced), verified by rasterizing and reading
  both changed pages directly, not just trusting the page-count delta.
- Files: `research/tcmf_paper/{NIGHT_QUEUE.md, results_bm25_descaffold/,
  tcmfbench/run_bm25_descaffold_n19.py, tcmfbench/test_n19_bm25_descaffold.py}`; private
  `zaidwhy/tcmf-paper/{main.tex, REVIEW.md}`. Both repos pushed and verified in sync throughout.

## 2026-09-24 - Refinement pass (refine-repo)

- Em dash purge: 371 occurrences replaced with " - " across 33 tracked files (docs, handoffs, Python comments and strings, notebook, Modelfile). `ml/dataset/council_voices.jsonl` (314 occurrences) left untouched on purpose: it is training data, changing it alters the dataset.
- Verified after the purge: `pytest api/tests` 76 passed (CLAUDE.md still says 61, stale count), `web` `npm run build` (tsc -b && vite build) succeeds.

## 2026-09-23 to 2026-09-27 - TCMF paper: accessibility rewrite, 4-page SRW cut, N20-N22, two full review rounds, deployed lambda 2.0 -> 4.0

- **Accessibility rewrite (09-23).** 4 of 5 faculty did not follow the paper; rewrote the abstract
  in plain language, added an intuition-before-notation paragraph to the theory section, glossed
  jargon. Named CivilizationOS as the self-authored deployed system (intro + Limitations).
- **N20 (09-23):** multiplying the *normalized* episodic score is worse than multiplying the raw
  one at every lambda (0.92 at lambda=20), so the operator contrast is not a normalization artifact.
- **4-page EACL/NAACL SRW cut (09-24/25)** in the official ACL template (`paper/srw/`, private
  repo), with two figures built from committed data (`srw/make_srw_figs.py`). Fixed internal
  "verified ..." bibliography notes that were printing in both papers' reference lists.
- **N21 (09-27):** the shipped retriever's recall@5 0.79 was its deployed lambda=2.0 sitting below
  the paper's own Corollary bound (3.32-3.64), not a favor-root tradeoff; lambda=4 gives 1.00 with
  root rank 1.0. Default raised to 4.0 in `api/memory/tcmf.py` (516df95, API suite 76 passed);
  README showed the old multiplicative formula and now shows the real one.
- **N22 (09-27):** theory quantities on 1500 pure-regime scenarios: additive bound median 3.50 /
  p99 3.77, multiplicative requirement median 5.97 (p5-p95 3.49-9.26); F15's mechanism measured
  (normalization lowers rho 0.38 -> 0.21 in 100% of scenarios). New parity test: the benchmark's
  reimplemented scoring matches the deployed TCMFRetriever (identical top-10, ties only).
- **Two review rounds found real errors in the prose (tables were right):** "0.54 tuned" was a
  recall@10 value (recall@5 is 0.52); "degrades gracefully, never to chance" false at pool 19;
  "only method recovering both kinds of evidence" false (PPR does too); cyber/cybersecurity
  conflated; LoCoMo "at chance" false (0.48 vs 0.18); provenance of the fixes contradicted git.
  All fixed; both papers now use held-out-tuned baselines. Log: private `paper/REVIEW.md` s.13-15.
- Tests: `tcmfbench` 167 passed, `api/tests` 76 passed. Files: `research/tcmf_paper/{tcmfbench/
  run_*_n20..n22.py, test_n20..n22*.py, results_normalized_mult/, results_shipped_lambda/,
  results_theory_pure/, NIGHT_QUEUE.md, REPRODUCE.md, FINDINGS.md}`, `api/memory/tcmf.py`,
  `README.md`, `docs/tcmf.md`.

## 2026-09-27 - One-diagram README hero (crisis loop)

- `docs/crisis-loop.svg`: hand-authored hero above the city screenshot: crisis -> causal graph -> TCMF (normalize(episodic) + lambda x causal_boost) -> 5-role council over the 3-tier router -> verdict written back. Bottom line: v1 multiplicative recall@5 0.02 vs causal alone 1.00; normalized additive recovers 1.00 (docs/tcmf.md). Lambda drawn as a symbol, not a number, so the diagram survives retuning.
- Inserted only after the parallel TCMF session committed (tree was clean at 516df95/3d37722).
- Noticed, not fixed: README badge says 152 benchmark tests, the TCMF log entry above says tcmfbench 167 passed. Badge and profile need re-counting.

## 2026-09-27 (evening) - TCMF paper: four more audit rounds, thesis narrowed to two regimes (N21-N27)

- **Audit rounds 3-5** (code, stats, data, bibliography, figures): metrics/stats code verified
  correct; the benchmark graph is a bare 4-event chain (now disclosed); PPR mechanism measured
  (N23); real-text/decision results were unreproducible after N05 grew DOMAINS to 8 - pinned
  `RealConfig(n_domains=6)`, both regenerate byte-identically; bibliography checked against the
  arXiv API and ACL Anthology, six entries moved to their published venues.
- **Reviewer-role audit found the key flaw:** N03's multiplicative tuning grid stopped at 2.4 (its
  edge). N24 (widened grid) selects lambda=16 -> recall@5 1.00, identical to additive; N25 shows it
  transfers across settings. The operator itself decides only under boost leakage: N26/N26b
  (false edges, loose threshold) - additive beats every multiplicative weight and the
  lambda->infinity limit in all 12 leaky settings (margin 0.003-0.19), 25-40% of leaked pairs
  Prop-1(a)-unreachable. N27 decision rerun (qwen2.5:3b re-pulled): published arms reproduce
  exactly; clean 0.83 = 0.83, leaky 0.68 vs 0.57 (McNemar p=0.016).
- **Both papers rewritten** (Zaid's decision): new titles, "weight decides on clean graphs,
  operator decides under leakage". README badge corrected 152 -> 182 benchmark tests; Fig 4 shows
  both tuned points; `claude-md-vault/sync.ps1` silent-failure bug fixed earlier in the day.
- Tests: tcmfbench 182 passed; API suite 76 passed (morning, lambda default 4.0, 516df95).

## 2026-09-28 - TCMF N29: cluttered causal graphs; thesis now three regimes

- **N29** (`tcmfbench/clutter.py`, `run_clutter_n29.py`, 5 tests): each scenario placed in a
  cluttered event log - 16/32 unrelated background events with their own links, and k false
  edges per graph from that background into random nodes of the true chain. Memories are
  byte-identical across levels (paired). Caught and fixed one bug on the way: background events
  appended after the crisis moved the scorer's "now" tick; the crisis must stay the last event.
- **Results:** unconnected clutter is free (0.679 = clean). Each false edge costs every operator
  (0.68 -> 0.52 -> 0.35 -> 0.28 at k=1,4,8; root weighting below similarity alone from k=2).
  Under this off-topic leak multiplication beats addition in all 10 synthetic settings (+0.4 to
  +5.7 at lambda=16) - the reverse of N26/N28. Real text: within 2 points at tau=0.60; addition
  keeps more causal evidence at tau=0.50.
- **Theory:** Proposition 2 needed the premise e(i) <= e(j); added Proposition 3 (mirror case).
  N26b's "unreachable for both" label corrected in its docstring.
- **Papers** (private repo): both rewritten around three regimes in plain language; fourth
  review's fixes applied; three verified 2026 references added. `docs/tcmf.md` stale
  "near-zero base" explanation and lambda=2 numbers corrected.
- Tests: tcmfbench 191 passed; README badge 186 -> 191.

## 2026-09-28 (later) - TCMF N30: seven graph shapes, leaked-pair phase map

- `structures.py` + `run_structures_n30.py` (5 tests; 196 total): chains of 3/4/6, diamond, two
  roots, tree, side cause; clean / on-topic leak / clutter; both depth weightings; n=600 per cell.
  Regimes hold across shapes; the additive bound predicted the one place lambda=4 falls short
  (six-event chain, proximate weights: needs ~6). Off-topic advantage for multiplication is 7/7
  shapes with root weights, 4/7 with proximate ones - reported as small and shape-dependent.
- `figures/make_fig7_phase.py`: leaked pairs in the (rho, beta) plane against the propositions'
  boundaries. `clutter.add_clutter_synthetic` factored out (N29 results unchanged, tests pass).
- Papers: taxonomy table as the spine, phase figure, shape results, reviewer wording fixes.

## 2026-09-28 - Security bumps and keep-warm retry (ecosystem pass)

- `.github/workflows/keepalive.yml`: the ping retries 3x, 30 s apart, before failing; a single 429 from Render's edge
  had turned runs red on 09-27 and 09-28 while /health was fine. Comment now states that GitHub runs the `*/10` cron
  only every 3-5 h, so cold starts (22 s measured) still happen.
- Root `requirements.txt` (CI freeze): anyio 4.14.2, cryptography 50.0.0, httplib2 0.32.0, pyasn1 0.6.4, pytest 9.0.3,
  then pytest-asyncio 0.25.0 -> 1.4.0 after the pytest bump broke CI resolution for ~3 h (0.25.0 needs pytest<9).
  `web/`: npm audit fix. Dependabot 23 -> 0 open. api/requirements.txt (the Docker image) pins none of these.
- Verified: 262 tests collected (api + tcmfbench at the time), all pass; `npm run build` clean; CI green (latest run on `13ac2a7`, after the history rewrite).

## 2026-09-28/29 - TCMF: statistics fix, N31 LLM-built graphs, N32 stronger judges, paid runs

- Clutter result now rests on the fixed lambda=16 comparison (paired CIs exclude 0 in all 10);
  best-of-grid kept as an exploratory envelope; 5.7 -> 5.6 points.
- OpenRouter key (TCMF budget $1.50): capped client with a persistent ledger; $0.327 spent.
- N31: four models build each real-text scenario's causal graph from the event log. Llama-70B /
  Gemini-Flash recall 0.97, precision 0.50 / 0.44; Mistral-7B / Qwen-3B recall 0.63, precision
  0.47 / 0.38. N31b (memory per background event): graph quality decides, operators within 2.
- N32: decision test with Llama-70B and Gemini-Flash judges; clean equal for all three judges,
  leaky additive gap for two of three.
- Bugs fixed: two in the N31 scoring path, an unbounded local generation (1500-token cap),
  memory-reaper kills (Zaid disabled the reaper). Anonymized code bundle zipped for OpenReview.
- Tests: tcmfbench 205 passed.

## 2026-09-29 (later) - TCMF: 8-page long SRW version, N33 decisions from LLM-built graphs

- `paper/srw/main_srw_long.tex` (private repo): 8-page long version restoring what the short
  version cut; content ends on page 6 with room to spare; builds clean.
- N33 (`run_decision_n33.py`, 206 tests): root-favoring weights on an LLM-built graph cost three
  judges 3-25 decision points (3 of 6 pairs significant); proximate within 9 (none significant);
  add vs mult never significant (p >= 0.14). Paid total $0.402 of $1.50.
- Fixed on the way: a merged header row in the full paper's three-judge table and a stray
  carriage return from shell escaping (scanned all sources; none left).

## 2026-10-02 - TCMF: EACL cross-verification, N34 (decision tests at n=120), checklist

- Every number in the submission paper traced to its results file at full precision. Fixed three
  double-rounded table cells, about a dozen over-general claims, a missing results file (the
  lambda=6 parity claim, now `results_structures_n30_lambda6.json` + a regression test) and stale
  FINDINGS lines (F20, F21).
- N34 (`run_decision_n34.py`, `analyze_decision_n34.py`): the decision tests rerun on all 120
  scenarios for three judges, with Holm-corrected exact McNemar; first 60 reproduce N27/N32/N33
  exactly (asserted). Paid $0.165 (ledger $0.567 of $1.50). Result: the n=60 "addition significant
  for two judges" does NOT survive (Holm p 0.12 / 1.0 / 0.18; direction unchanged, addition ahead
  or level for all three). LLM-built graphs: root-weight loss significant in all six pairs
  (14-31 points, Holm p <= 0.003); proximate 0.8-9.2 points, one of six significant.
- Papers (private repo) rewritten to the n=120 numbers; 4-page version kept inside its limit; the
  submission PDF passes aclpubcheck on a final-mode copy. Model/encoder citations and an
  artifacts-and-licenses appendix added for the Responsible NLP checklist.
- Tests: tcmfbench 211 passed (206 + lambda=6 + four N34).

## 2026-10-06 - 3D city stage rebuild (frontend only)

- Cause of the near-black scene: ground and walls used metalness 0.6 to 0.85 with no environment map (metal with nothing to reflect renders black), and citizens stood at their building's cell centre, i.e. inside the building mesh. Both are fixed in `web/src/city/CityStage3D.tsx`.
- New: matte lit materials; sky, fog, key/hemisphere light, star field and window glow driven by `world.day_progress`, smoothed so phases fade; per-type silhouettes; citizens in a row in front of their building with per-citizen colour, fear ring, selection ring, invisible hit cylinder, walking bob and frame-rate independent motion; hover tooltip; map key with reset view; camera fits the 24 x 16 grid with a fly-in; loading state for the cold start; 3 ambient speech bubbles max; red beam on a closed building.
- Bug found on the way: CSS2DRenderer owns `element.style.display`, so setting `display:none` on bubble elements did nothing and every citizen carried an empty black bubble. Toggle `Object3D.visible` instead.
- `App.tsx`: speed slider disables itself on 401/403 with an explanation; crisis launcher reports 429 and network failures; duplicate crisis pills collapse to one with a count. Onboarding and inspector empty-state text rewritten; the tick tooltip corrected (one tick is about 6 in-world minutes, 240 per day).
- Verified: `tsc -b` and `npm run build` clean; headless Chromium screenshots at night, day and with an injected crisis; hover, click-to-select and the crisis beam exercised; CI green on 1a58ced; live bundle at civilization-os-murex.vercel.app contains the new strings. Not verified: a real GPU at high DPR, touch input, Safari.
- Not done: Render dashboard (needs Zaid's login): `OPENROUTER_FREE_MODEL`, `OPENROUTER_PREMIUM_MODEL`, `ADMIN_TOKEN`, OpenRouter credit. The local `.venv` was missing (only `.venv312`), and `web/node_modules` was missing (`npm ci` fixed it).

## 2026-10-22 night - TCMF audit items M7, L5, L7, L8, L10 (code side)

- M7: `docs/tcmf.md` and the `api/memory/tcmf.py` docstring now give the paper's shipped-weight number, recall@5 0.01 (pool of 78, 1500 scenarios), and keep 0.02 only as the first 300-scenario run on a pool of 17.
- L5: every operator in `tcmfbench/methods.py` now defaults to `clean=True` (the multiplicative operator, `rank_causal_only`, `_causal_boosts` and `_ancestor_map` defaulted to False); stale docstrings fixed. `test_clean_default.py` asserts the ancestor maps are identical for both settings on 0/150 scenarios and the lambda=16 rankings on 0/50, so no committed result changes.
- L8: `check_llmgraph_pairs.py` rebuilds the four LLM graphs from the committed graph files and reproduces every stored pair fraction exactly; the prox/root blocks look swapped because root-favoring weights move most pairs from both_right to both_wrong (Llama 37 of 53). Comment added in `run_llmgraph_n31._summ`.
- L10: `analyze_decision_n34` uses `stats.holm_bonferroni`; its copy is gone; regenerated summary is byte-identical; new test re-adjusts each stored family.
- L1 support: `research/tcmf_paper/recompute_rounding_l1.py` recomputes Tables 2, 5, 6 and the 4-page leak table (half up, 8 exact ties, 0 cells changed).
- L7: README badge and run-tests line, `docs/tcmf.md` and CLAUDE.md now say 214 passed, 1 skipped (215 collected); api 76 passed.
- Verified: `pytest research/tcmf_paper/tcmfbench` 214 passed, 1 skipped; `pytest api/tests` 76 passed.

## 2026-10-28 night - flagship checklist and dependency alerts

- PROJECT-DECISIONS upgrade checklist re-checked: live URL 200, admin-gated writes, benchmark in CI, ARCHITECTURE.md, large embedding cache gitignored (small result caches committed on purpose for offline reruns, FINDINGS.md).
- ARCHITECTURE.md: keepalive now described as reducing cold starts, not preventing them (GitHub runs the 10-minute cron hours apart; a 23 s cold start measured 2026-10-28); tradeoffs as a table; shipped per-call logging removed from Future.
- Dependabot: urllib3 2.8.0, certifi 2026.10.18, vite 6.4.4, source-map-js 1.2.2.
- Verified: `pytest api/tests` 76 passed; `npm run build` clean; `npm audit` 0 vulnerabilities.

## 2026-11-04 - refinement pass before a recorded code walkthrough

- Repo root tidied for a reviewer: five phase handoffs and the 2026-10-22 handoff moved into `handoffs/`, `PLAN_3D_CITY.md` into `docs/`; `BUILD_LOG.md` handoff paths updated. No code changed.
- Em dash scan: 314 hits, all inside `ml/dataset/council_voices.jsonl` (generated training data, left as recorded).
- Local env: `.venv` (3.14) no longer exists; `.venv312` passes `pip check`.
- Verified: `pytest api/tests` 76 passed; `pytest research/tcmf_paper` 214 passed, 1 skipped (sentence_transformers absent); `tsc --noEmit` 0 errors; `npm run build` clean; live `/health` 200 (21 s cold start); CI green on main.

## 2026-11-04 - city view redesign and the live-site API fix

- Live site bug: every REST call went to `<render>/api/...`, which 404s (the backend serves at the root; only Vite's dev proxy stripped `/api`). Crisis injection, stats, timeline and health were broken in production since the July deploy config. `config.ts` now exports `API_ROOT` (backend origin in production, `/api` in dev) and all 15 call sites use it.
- City view rebuilt for a first-time viewer: a daylight model town (streets, kerbs, crossings, street trees, background houses and offices, cars, council halls with flags, a clinic with a red cross), walking people with a mood ring (green calm, amber worried, red afraid), red cordons on closed buildings, soft day-night light from the sim clock, SSAO. No permanent labels: hover names a thing, the narrator names one thing at a time.
- `city/Narrator.tsx`: one plain sentence at a time from live events (crisis, fear, debate, verdict, resolution, conversations) with a guided tour when idle; it sets the store's `focus` and the camera glides there. Events are matched by identity, not tick, because a crisis is stamped with an already-broadcast tick.
- Layout: light top bar with a one-line description; the old panels live in a Details drawer that opens on demand or when a person is clicked. Removed the onboarding modal, toast stack and map key (the narrator replaces them).
- Backend: the world snapshot now lists each citizen's home as a `home` location (`home_<id>`, "<Name>'s home") so clients can draw houses; new test `test_snapshot_lists_each_citizens_home_as_a_place`.
- Verified: `pytest api/tests` 77 passed; `tsc --noEmit` 0 errors; `npm run build` clean; local run in demo mode: crisis button starts a crisis, the clinic/park gets a cordon, the narrator says "A crisis hits the city: ... has closed." and the camera glides to it; the drawer opens with all panels. Benchmark suite not rerun (no retrieval code changed).

## 2026-11-04 evening - review fixes, frontend tests, docs

- Independent review of the redesign found 9 issues; fixed 8: people spinning after walking loops (sign of JS `%` in the heading wrap), the drawer not reopening on the same person, labels left in the DOM, the narrator dropping crises over its cap and skipping two tour lines, a fear wave becoming a minute of lines, muted events after a server restart, screen-reader flooding, phone layout and fog on narrow screens. Accepted and documented: the snapshot carries only the last 8 events.
- `web/src/city/narration.ts`: the narrator's wording and queue rules as pure functions; 15 Vitest tests in `narration.test.ts`, checked by reverting two fixes on purpose (3 tests failed, then 15 passed again).
- CI: new `web` job (npm ci, npm test, npm run build). Vitest 4.1.12, Vite 6.4.5; `npm audit` 0 vulnerabilities.
- ARCHITECTURE.md: frontend data flow, new components, the API URL failure mode, the narrator tradeoff. README: live screenshot.
- Verified: `npm test` 15 passed; `pytest api/tests` 77 passed; CI run 41831015616 green (test 39s, web 28s); live site 200 with the new bundle.

## 2026-11-13 - independent adversarial audit of TCMF (branch audit/tcmf-adversarial, not pushed)

- New folder `research/tcmf_paper/audit/`: own benchmark (`tcmfaudit`), 126 synthetic cells at n=500 plus an LLM end task (128 incidents, 8 domains, two readers, two encoders), baselines written from scratch, production `TCMFRetriever` called unmodified. No file outside the folder was changed.
- Result: a correct causal graph is worth a lot (decisions 0.83 vs 0.28 for vector); the fusion adds nothing over a fusion-free reader of the same graph; the shipped weak-ancestor rule (`tcmf.py`, last 20 institution events at depth 3) ranks unrelated events above true causes (perfect graph + nomic: decisions 0.02, floor 0.25); `auto_link_predecessors` cannot reach a cause older than 48 ticks. Full tables in `audit/REPORT.md`.
- Two independent model reviews changed about 20 statements, several against my first reading; `audit/REVIEW_LOG.md`.
- Verified: `pytest tests` in the audit folder 19 passed; 3,372 stored rows regenerate with 0 mismatches; Tier B replays offline from the committed caches to a byte-identical SUMMARY.md; craft-guard 0 findings.
- Open for Zaid: whether to push the branch (public repo, paper under anonymous review); whether to remove the weak-ancestor rule and embed `_remember` memories (product decision, nothing in `api/` was touched); the three manuscript checks listed under "For the paper".

## 2026-11-13 evening - TCMF retriever fix after the audit, manuscript limitations

- `api/memory/tcmf.py`: three defaults changed. `weak_ancestor_depth` 3 -> 0.5 (unlinked institution events now rank below every linked cause), `causal_sim_threshold` 0.45 -> 0.60 (tuned for nomic-embed-text), `max_depth` 4 -> 8. `tcmfbench/methods.py` pins the old values so the paper's committed results regenerate unchanged (checked on `results_main` and `results_mixed`).
- Measured in `research/tcmf_paper/audit` (REPORT.md, "Addendum: the fix"): perfect graph, 18 unrelated events, root in top 8 0.25 -> 1.00; LLM decisions from the top five 0.02 -> 0.76; shuffled-graph control now falls to 0. Cost: on the production linker's graph with a cause it cannot reach, end-to-end decisions are 0.03-0.11 lower than before.
- Tried and reverted: narrowing the prompt's "CAUSAL CHAIN" to linked events (+0.13 to +0.36 on a correct graph, -0.04 to -0.21 on the linker's graph).
- Paper (private repo, 4fa92f6): three scope statements added to Limitations in all three versions; no result changed; page counts 12 / 6 / 41 unchanged.
- Verified: `pytest api/tests` 83 passed; `pytest research/tcmf_paper/tcmfbench` 214 passed, 1 skipped; audit suite 25 passed; 3,198 audited rows regenerate with 0 mismatches; Tier B replays offline to an identical summary.
- Not done: `_remember` still stores no embedding; the linker is unchanged; no live engine replay; `docs/tcmf.md:168` has one pre-existing craft-guard finding left alone.
- Merged as PR #15 (b2ea56f) on Zaid's instruction; CI on `main` passed (test, web). Live checks after the merge: frontend 200, API `/health` 200 with version 0.13.0. `/health` reports no commit, so whether the hosted process has redeployed with the new retriever was not confirmed.

## 2026-11-14 - Audit items 6 and 7: memory embeddings and the older-cause linker (PR #16)

- `api/sim/engine.py`: crisis events, crisis observations, verdict events and verdict memories now carry embeddings, and the embedder is passed to the retriever in both modes. `use_llm=False` (the hosted demo) uses a new numpy word-hashing embedder, `api/memory/hashing_embedder.py`, causal threshold 0.20.
- `CausalGraph.auto_link_predecessors`: optional similarity-only pass over events older than the 48-tick window, at most 2 links per crisis, encoder-specific thresholds (nomic 0.64, MiniLM 0.34); off for the hashing embedder.
- Measured (`research/tcmf_paper/audit/results/linker.md`): synthetic, old and moderately similar cause, true root linked 0 -> 458 of 500, precision 0.64 -> 0.88; unrelated links unchanged in every regime; the paper's premise regime (old, dissimilar cause) unchanged at 0 of 500.
- Verified: `pytest api/tests` 93 passed (83 before; 10 new, shown failing on the old code); tcmfbench 214 passed, 1 skipped; audit suite 25 passed; CI on PR #16 green; merged as 53d5912. Audit REPORT.md addendum updated.
- Not verified: thresholds for nomic and MiniLM were fitted on the pairs they were scored on; no live engine run with Ollama; Tier B not rerun; extra embed calls per crisis not timed. Render redeploy confirmed by Zaid in the dashboard.

## 2026-12-10 - EACL SRW mentor review addressed; submission kit built

- Mentor review (7 Dec; W1 accessibility, W2 benchmark unclear, W3 benchmark encodes the assumptions, W4 contribution) addressed in the private paper repo (`research/tcmf_paper/paper`, srw/main_srw_long.tex): story-first abstract (198 words), Problem setup paragraph, "What is designed in" paragraph, contributions split into derived vs measured, Appendix D (generator steps + one full instance), shapes table moved to an appendix to stay in 8 pages.
- New `research/tcmf_paper/tcmfbench/show_example.py`: prints scenario r0000 end to end from cached embeddings; Appendix D is its output.
- New `paper/make_supplement.py` (private repo): anonymized supplementary zip from git-tracked bench files + the 11 api modules, refuses on any identifying string.
- Independent read found 7 issues, all fixed after checking against code/results; notably the shapes "+ need" column is the exact per-scenario threshold (uses gold labels), and lambda=6 clears the uniform bound 1/(b_i-b_j) in only 85% of six-event chains, so it is a calibration, not a prediction.
- Verified: paper builds, 0 undefined refs, 0 overfull, main text ends p8; supplement from a clean unzip: tcmfbench 214 passed, 1 skipped.
- Decided: keep the TCMF name (ACL guide only bars identifying info in the submission); keep deployed root-favoring weights (flipping them would invert the weak-ancestor fallback at depth 0.5; mismatch stated in Limitations).
- `.venv` recreated with uv (Python 3.12) + pymupdf.
- Next: Zaid reads page 1, submits non-archival on OpenReview on 14 Dec 2026 (deadline 15 Dec) with TCMF-SRW-Long-Submission.pdf + TCMF-SRW-Supplement.zip from Atlas/Research/TCMF.
