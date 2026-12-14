# HeadsUp on hydra-db/selfgraph (live, read-only)

Code at `1fe4d9fdd0`. 32 open PRs, 30 of them edit indexed code.
31 PR pairs overlap: 8 edit the same function or method, 6 only the same file, and 17 edit declarations joined by a direct call edge. **6 call-edge pairs share no code file** (4 distinct edges), so a file-overlap check would not flag them.

Scope: source files only (tests, docs and examples are not indexed); PR diffs are mapped onto the current HEAD, so a PR far behind main can map imprecisely. An overlap means "read the other PR first", not a proven conflict.

| PR | Author | PR | Author | How they collide | Where |
|---|---|---|---|---|---|
| PR #1439 | @Sarcastic-Soul | PR #1362 | @Vedant817 | call edge, no shared file | `as_input <-> check_settings` |
| PR #1455 | @adityamishra-hydradb | PR #1439 | @Sarcastic-Soul | call edge, no shared file | `check_settings <-> as_input` |
| PR #1533 | @sahilahmed21 | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1533 | @sahilahmed21 | PR #1362 | @Vedant817 | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1538 | @Vedant817 | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `SelfGraph.checkAnswerable <-> buildParser` |
| PR #1546 | @Vedant817 | PR #1450 | @Vaibhaav-Tiwari | call edge, no shared file | `checked_cypher <-> build_parser` |
| PR #1362 | @Vedant817 | PR #824 | @jaywyawhare | call edge | `_build_store <-> _default_store_path, _build_store <-> _falkor_store, _build_store <-> _require_store_file, _local_store <-> _default_store_path, _local_store <-> _require_store_file, check_settings <-> _require_server_uri` |
| PR #1402 | @aijadugar | PR #1362 | @Vedant817 | call edge | `migrate_graph <-> _build_store, migrate_graph <-> check_settings, migrateGraph <-> buildParser, migrateGraph <-> buildStore, migrateGraph <-> checkSettings` |
| PR #1402 | @aijadugar | PR #824 | @jaywyawhare | call edge | `migrate_graph <-> _default_store_path` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1402 | @aijadugar | call edge | `build_parser <-> migrate_graph` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1362 | @Vedant817 | call edge | `build_parser <-> _add_globals, relationCommands <-> buildParser` |
| PR #1455 | @adityamishra-hydradb | PR #1450 | @Vaibhaav-Tiwari | call edge | `_add_globals <-> build_parser, main <-> build_parser, migrate_graph <-> build_parser, buildParser <-> relationCommands` |
| PR #1455 | @adityamishra-hydradb | PR #1402 | @aijadugar | same function | `migrate_graph, _launch, ensure_node` |
| PR #1455 | @adityamishra-hydradb | PR #1362 | @Vedant817 | same function | `_add_globals, _local_store, check_settings, buildParser, checkSettings, localStore` |
| PR #1455 | @adityamishra-hydradb | PR #824 | @jaywyawhare | call edge | `_local_store <-> _default_store_path, _local_store <-> _require_store_file, check_settings <-> _require_server_uri, migrate_graph <-> _default_store_path, buildParser <-> SelfGraph.diff` |
| PR #1457 | @adityamishra-hydradb | PR #1455 | @adityamishra-hydradb | same function | `_pip_command, _local_store, localStore` |
| PR #1457 | @adityamishra-hydradb | PR #1362 | @Vedant817 | same function | `_local_store, localStore` |
| PR #1457 | @adityamishra-hydradb | PR #824 | @jaywyawhare | call edge | `_local_store <-> _default_store_path, _local_store <-> _require_store_file` |
| PR #1479 | @sumeethofficial-svg | PR #1457 | @adityamishra-hydradb | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1455 | @adityamishra-hydradb | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1439 | @Sarcastic-Soul | call edge | `update_entities <-> _validate_entity_identity` |
| PR #1485 | @cipoklean | PR #1455 | @adityamishra-hydradb | same function | `ensure_node` |
| PR #1485 | @cipoklean | PR #1402 | @aijadugar | same function | `ensure_node, LocalHydraDBStore.initialize` |
| PR #1499 | @saurav-shakya | PR #1485 | @cipoklean | same file | `` |
| PR #1505 | @PrathamS1 | PR #1450 | @Vaibhaav-Tiwari | call edge | `get_relation_current <-> version_as_of, getRelationCurrent <-> versionAsOf` |
| PR #1538 | @Vedant817 | PR #1533 | @sahilahmed21 | same function | `answerability, answerability` |
| PR #1538 | @Vedant817 | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1538 | @Vedant817 | PR #1362 | @Vedant817 | call edge | `SelfGraph.checkAnswerable <-> buildParser` |
| PR #1545 | @ygxio | PR #1499 | @saurav-shakya | same file | `` |
| PR #1545 | @ygxio | PR #1485 | @cipoklean | same file | `` |
| PR #1546 | @Vedant817 | PR #824 | @jaywyawhare | same function | `cypherNotes` |
