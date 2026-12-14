# HeadsUp on hydra-db/selfgraph (live, read-only)

Code at `76402e5d1c`. 28 open PRs, 26 of them edit indexed code.
24 PR pairs collide: 9 edit the same function, 15 edit functions joined by a call edge, and **5 of those share no file**, so a file-overlap check would miss them.

| PR | Author | PR | Author | How they collide | Where |
|---|---|---|---|---|---|
| PR #1439 | @Sarcastic-Soul | PR #1362 | @Vedant817 | call edge, no shared file | `as_input <-> check_settings` |
| PR #1455 | @adityamishra-hydradb | PR #1439 | @Sarcastic-Soul | call edge, no shared file | `check_settings <-> as_input` |
| PR #1533 | @sahilahmed21 | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1533 | @sahilahmed21 | PR #1450 | @Vaibhaav-Tiwari | call edge, no shared file | `checkCitations <-> file:typescript/src/mcp.ts` |
| PR #1533 | @sahilahmed21 | PR #1362 | @Vedant817 | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1362 | @Vedant817 | PR #824 | @jaywyawhare | call edge | `_build_store <-> _default_store_path, _build_store <-> _falkor_store, _build_store <-> _require_store_file, _local_store <-> _default_store_path, _local_store <-> _require_store_file, check_settings <-> _require_server_uri` |
| PR #1402 | @aijadugar | PR #1362 | @Vedant817 | call edge | `migrate_graph <-> _build_store, migrate_graph <-> check_settings, migrateGraph <-> buildParser, migrateGraph <-> buildStore, migrateGraph <-> checkSettings` |
| PR #1402 | @aijadugar | PR #824 | @jaywyawhare | call edge | `migrate_graph <-> _default_store_path` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1402 | @aijadugar | call edge | `build_parser <-> migrate_graph` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1362 | @Vedant817 | call edge | `build_parser <-> _add_globals, relationCommands <-> buildParser` |
| PR #1455 | @adityamishra-hydradb | PR #1450 | @Vaibhaav-Tiwari | call edge | `_add_globals <-> build_parser, main <-> build_parser, migrate_graph <-> build_parser, buildParser <-> relationCommands` |
| PR #1455 | @adityamishra-hydradb | PR #1402 | @aijadugar | same function | `migrate_graph, _launch, ensure_node` |
| PR #1455 | @adityamishra-hydradb | PR #1362 | @Vedant817 | same function | `_add_globals, _local_store, check_settings, buildParser, checkSettings, localStore` |
| PR #1455 | @adityamishra-hydradb | PR #824 | @jaywyawhare | call edge | `_local_store <-> _default_store_path, _local_store <-> _require_store_file, check_settings <-> _require_server_uri, migrate_graph <-> _default_store_path, buildParser <-> SelfGraph.diff` |
| PR #1457 | @adityamishra-hydradb | PR #1455 | @adityamishra-hydradb | same function | `file:src/selfgraph/errors.py, file:typescript/src/errors.ts, _pip_command, _local_store, localStore` |
| PR #1457 | @adityamishra-hydradb | PR #1362 | @Vedant817 | same function | `_local_store, localStore` |
| PR #1457 | @adityamishra-hydradb | PR #824 | @jaywyawhare | call edge | `_local_store <-> _default_store_path, _local_store <-> _require_store_file` |
| PR #1479 | @sumeethofficial-svg | PR #1457 | @adityamishra-hydradb | same function | `file:src/selfgraph/errors.py, file:typescript/src/errors.ts` |
| PR #1479 | @sumeethofficial-svg | PR #1455 | @adityamishra-hydradb | same function | `file:src/selfgraph/errors.py, file:typescript/src/errors.ts` |
| PR #1479 | @sumeethofficial-svg | PR #1439 | @Sarcastic-Soul | call edge | `update_entities <-> _validate_entity_identity` |
| PR #1485 | @cipoklean | PR #1455 | @adityamishra-hydradb | same function | `ensure_node` |
| PR #1485 | @cipoklean | PR #1402 | @aijadugar | same function | `ensure_node, LocalHydraDBStore.initialize` |
| PR #1499 | @saurav-shakya | PR #1485 | @cipoklean | same function | `file:typescript/src/stores/hydradb.ts` |
| PR #1505 | @PrathamS1 | PR #1450 | @Vaibhaav-Tiwari | call edge | `get_relation_current <-> version_as_of, getRelationCurrent <-> versionAsOf` |
