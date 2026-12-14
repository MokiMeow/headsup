# HeadsUp on hydra-db/selfgraph (live, read-only)

Code at `c727aca62b`. 47 open PRs, 44 of them edit indexed code.
166 PR pairs overlap: 17 edit the same function or method, 102 only the same file, and 47 edit declarations joined by a direct call, construct or inherit edge. **22 call-edge pairs share no code file** (29 distinct edges), so a file-overlap check would not flag them.

Scope: source files only (tests, docs and examples are not indexed); PR diffs are mapped onto the current HEAD, so a PR far behind main can map imprecisely. An overlap means "read the other PR first", not a proven conflict.

| PR | Author | PR | Author | How they collide | Where |
|---|---|---|---|---|---|
| PR #1439 | @Sarcastic-Soul | PR #1362 | @Vedant817 | call edge, no shared file | `as_input <-> check_settings` |
| PR #1439 | @Sarcastic-Soul | PR #824 | @jaywyawhare | call edge, no shared file | `validateFacts <-> Insert.apply` |
| PR #1455 | @adityamishra-hydradb | PR #1439 | @Sarcastic-Soul | call edge, no shared file | `check_settings <-> as_input` |
| PR #1533 | @sahilahmed21 | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1533 | @sahilahmed21 | PR #1362 | @Vedant817 | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1538 | @Vedant817 | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `SelfGraph.checkAnswerable <-> buildParser` |
| PR #1545 | @ygxio | PR #1430 | @Vedant817 | call edge, no shared file | `GraphPrimitives.matchNodes <-> listEntities` |
| PR #1546 | @Vedant817 | PR #1450 | @Vaibhaav-Tiwari | call edge, no shared file | `checked_cypher <-> build_parser` |
| PR #1574 | @vaibhav4046 | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1574 | @vaibhav4046 | PR #1362 | @Vedant817 | call edge, no shared file | `checkCitations <-> buildParser` |
| PR #1583 | @sahilahmed21 | PR #1582 | @adityamishra-hydradb | call edge, no shared file | `mask_uri <-> read_commits, maskUri <-> readCommits` |
| PR #1583 | @sahilahmed21 | PR #1580 | @aijadugar | call edge, no shared file | `mask_uri <-> migrate_graph, maskUri <-> migrateGraph` |
| PR #1583 | @sahilahmed21 | PR #1362 | @Vedant817 | call edge, no shared file | `mask_uri <-> SQLiteStore.__init__, maskUri <-> SQLiteStore.constructor` |
| PR #1583 | @sahilahmed21 | PR #824 | @jaywyawhare | call edge, no shared file | `mask_uri <-> _require_server_uri, maskUri <-> falkorAddress` |
| PR #1588 | @debojyoti10CC | PR #1574 | @vaibhav4046 | call edge, no shared file | `stem <-> check_citations, stem <-> _covers, stem <-> checkCitations` |
| PR #1588 | @debojyoti10CC | PR #1533 | @sahilahmed21 | call edge, no shared file | `stem <-> check_citations, stem <-> _covers, stem <-> checkCitations, stem <-> covers` |
| PR #1591 | @thebhavye | PR #1546 | @Vedant817 | call edge, no shared file | `read_at <-> _cypher_notes, readAt <-> cypherNotes, SelfGraph.run_cypher <-> checked_cypher` |
| PR #1591 | @thebhavye | PR #1525 | @wolf1276 | call edge, no shared file | `read_at <-> inspect, readAt <-> inspect` |
| PR #1591 | @thebhavye | PR #1455 | @adityamishra-hydradb | call edge, no shared file | `SelfGraph.checkAnswerable <-> buildParser, SelfGraph.suggestSchema <-> buildParser` |
| PR #1593 | @kunalgoesbyken | PR #824 | @jaywyawhare | call edge, no shared file | `foldedWarnings <-> Insert.apply` |
| PR #1602 | @thebhavye | PR #1479 | @sumeethofficial-svg | call edge, no shared file | `unmerge <-> update_entity, unmerge <-> updateEntity` |
| PR #1602 | @thebhavye | PR #1427 | @Vedant817 | call edge, no shared file | `move_relations <-> schedule, moveRelations <-> schedule` |
| PR #1362 | @Vedant817 | PR #824 | @jaywyawhare | call edge | `_build_store <-> _default_store_path, _build_store <-> _falkor_store, _build_store <-> _require_store_file, _local_store <-> _default_store_path, _local_store <-> _require_store_file, check_settings <-> _require_server_uri` |
| PR #1426 | @Vedant817 | PR #1362 | @Vedant817 | same file | `` |
| PR #1428 | @Vedant817 | PR #1362 | @Vedant817 | same file | `` |
| PR #1428 | @Vedant817 | PR #824 | @jaywyawhare | same file | `` |
| PR #1429 | @Vedant817 | PR #1427 | @Vedant817 | same file | `` |
| PR #1430 | @Vedant817 | PR #1429 | @Vedant817 | same file | `` |
| PR #1430 | @Vedant817 | PR #1427 | @Vedant817 | same file | `` |
| PR #1439 | @Sarcastic-Soul | PR #1430 | @Vedant817 | same file | `` |
| PR #1439 | @Sarcastic-Soul | PR #1429 | @Vedant817 | same file | `` |
| PR #1439 | @Sarcastic-Soul | PR #1427 | @Vedant817 | same file | `` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1439 | @Sarcastic-Soul | same file | `` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1430 | @Vedant817 | same file | `` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1429 | @Vedant817 | same file | `` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1427 | @Vedant817 | same file | `` |
| PR #1450 | @Vaibhaav-Tiwari | PR #1362 | @Vedant817 | call edge | `build_parser <-> _add_globals, relationCommands <-> buildParser` |
| PR #1450 | @Vaibhaav-Tiwari | PR #824 | @jaywyawhare | same file | `` |
| PR #1455 | @adityamishra-hydradb | PR #1450 | @Vaibhaav-Tiwari | call edge | `_add_globals <-> build_parser, main <-> build_parser, migrate_graph <-> build_parser, buildParser <-> relationCommands` |
| PR #1455 | @adityamishra-hydradb | PR #1362 | @Vedant817 | same function | `_add_globals, _local_store, check_settings, buildParser, checkSettings, localStore` |
| PR #1455 | @adityamishra-hydradb | PR #824 | @jaywyawhare | call edge | `_local_store <-> _default_store_path, _local_store <-> _require_store_file, check_settings <-> _require_server_uri, migrate_graph <-> _default_store_path, buildParser <-> SelfGraph.diff` |
| PR #1457 | @adityamishra-hydradb | PR #1455 | @adityamishra-hydradb | same function | `_pip_command, _local_store, localStore` |
| PR #1457 | @adityamishra-hydradb | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1457 | @adityamishra-hydradb | PR #1362 | @Vedant817 | same function | `_local_store, localStore` |
| PR #1457 | @adityamishra-hydradb | PR #824 | @jaywyawhare | call edge | `_local_store <-> _default_store_path, _local_store <-> _require_store_file` |
| PR #1479 | @sumeethofficial-svg | PR #1457 | @adityamishra-hydradb | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1455 | @adityamishra-hydradb | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1439 | @Sarcastic-Soul | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1430 | @Vedant817 | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1429 | @Vedant817 | same file | `` |
| PR #1479 | @sumeethofficial-svg | PR #1427 | @Vedant817 | same file | `` |
| PR #1485 | @cipoklean | PR #1455 | @adityamishra-hydradb | same function | `ensure_node` |
| PR #1490 | @adityamishra-hydradb | PR #1455 | @adityamishra-hydradb | same file | `` |
| PR #1499 | @saurav-shakya | PR #1485 | @cipoklean | same file | `` |
| PR #1524 | @wolf1276 | PR #1425 | @Vedant817 | same file | `` |
| PR #1533 | @sahilahmed21 | PR #1524 | @wolf1276 | same file | `` |
| PR #1533 | @sahilahmed21 | PR #1425 | @Vedant817 | same file | `` |
| PR #1538 | @Vedant817 | PR #1533 | @sahilahmed21 | same function | `answerability, answerability` |
| PR #1538 | @Vedant817 | PR #1524 | @wolf1276 | same file | `` |
| PR #1538 | @Vedant817 | PR #1457 | @adityamishra-hydradb | same file | `` |
| PR #1538 | @Vedant817 | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1538 | @Vedant817 | PR #1428 | @Vedant817 | same file | `` |
| PR #1538 | @Vedant817 | PR #1425 | @Vedant817 | same file | `` |
| PR #1538 | @Vedant817 | PR #1362 | @Vedant817 | call edge | `SelfGraph.checkAnswerable <-> buildParser` |
| PR #1538 | @Vedant817 | PR #824 | @jaywyawhare | same file | `` |
| PR #1539 | @PrathamS1 | PR #1479 | @sumeethofficial-svg | same file | `` |
| PR #1539 | @PrathamS1 | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1539 | @PrathamS1 | PR #1439 | @Sarcastic-Soul | same file | `` |
| PR #1539 | @PrathamS1 | PR #1430 | @Vedant817 | same file | `` |
| PR #1539 | @PrathamS1 | PR #1429 | @Vedant817 | same file | `` |
| PR #1539 | @PrathamS1 | PR #1427 | @Vedant817 | same file | `` |
| PR #1545 | @ygxio | PR #1499 | @saurav-shakya | same file | `` |
| PR #1545 | @ygxio | PR #1485 | @cipoklean | same file | `` |
| PR #1545 | @ygxio | PR #1457 | @adityamishra-hydradb | same file | `` |
| PR #1545 | @ygxio | PR #1428 | @Vedant817 | same file | `` |
| PR #1545 | @ygxio | PR #1426 | @Vedant817 | same file | `` |
| PR #1545 | @ygxio | PR #1362 | @Vedant817 | same file | `` |
| PR #1546 | @Vedant817 | PR #1545 | @ygxio | same file | `` |
| PR #1546 | @Vedant817 | PR #1457 | @adityamishra-hydradb | same file | `` |
| PR #1546 | @Vedant817 | PR #1455 | @adityamishra-hydradb | same file | `` |
| PR #1546 | @Vedant817 | PR #1426 | @Vedant817 | same file | `` |
| PR #1546 | @Vedant817 | PR #1362 | @Vedant817 | same file | `` |
| PR #1546 | @Vedant817 | PR #824 | @jaywyawhare | same function | `cypherNotes` |
| PR #1551 | @0xNexuz | PR #1545 | @ygxio | same file | `` |
| PR #1551 | @0xNexuz | PR #1499 | @saurav-shakya | same file | `` |
| PR #1551 | @0xNexuz | PR #1485 | @cipoklean | same file | `` |
| PR #1555 | @cipoklean | PR #1551 | @0xNexuz | same file | `` |
| PR #1555 | @cipoklean | PR #1545 | @ygxio | same file | `` |
| PR #1555 | @cipoklean | PR #1499 | @saurav-shakya | same file | `` |
| PR #1555 | @cipoklean | PR #1485 | @cipoklean | same file | `` |
| PR #1563 | @cipoklean | PR #1555 | @cipoklean | same file | `` |
| PR #1563 | @cipoklean | PR #1551 | @0xNexuz | same file | `` |
| PR #1563 | @cipoklean | PR #1545 | @ygxio | same file | `` |
| PR #1563 | @cipoklean | PR #1499 | @saurav-shakya | same file | `` |
| PR #1563 | @cipoklean | PR #1485 | @cipoklean | same file | `` |
| PR #1574 | @vaibhav4046 | PR #1538 | @Vedant817 | same function | `answerability, answerability` |
| PR #1574 | @vaibhav4046 | PR #1533 | @sahilahmed21 | same function | `_terms, check_citations, _covers, _names_match, answerability, checkCitations` |
| PR #1574 | @vaibhav4046 | PR #1524 | @wolf1276 | same file | `` |
| PR #1574 | @vaibhav4046 | PR #1425 | @Vedant817 | same file | `` |
| PR #1576 | @batmnnn | PR #1574 | @vaibhav4046 | call edge | `check_answerable <-> answerability, checkAnswerable <-> answerability` |
| PR #1576 | @batmnnn | PR #1538 | @Vedant817 | call edge | `check_answerable <-> answerability, check_answerable <-> SelfGraph.check_answerable, checkAnswerable <-> answerability, checkAnswerable <-> SelfGraph.checkAnswerable` |
| PR #1576 | @batmnnn | PR #1533 | @sahilahmed21 | call edge | `check_answerable <-> answerability, checkAnswerable <-> answerability` |
| PR #1576 | @batmnnn | PR #1524 | @wolf1276 | same file | `` |
| PR #1576 | @batmnnn | PR #1425 | @Vedant817 | same file | `` |
| PR #1578 | @debojyoti10CC | PR #1487 | @debojyoti10CC | call edge | `_methods <-> _routes, methods <-> routesOf` |
| PR #1579 | @debojyoti10CC | PR #1578 | @debojyoti10CC | same file | `` |
| PR #1579 | @debojyoti10CC | PR #1487 | @debojyoti10CC | call edge | `_template <-> _routes, template <-> routesOf` |
| PR #1580 | @aijadugar | PR #1563 | @cipoklean | call edge | `emptyEdgeFilter <-> HydraDBStore.matchEdges` |
| PR #1580 | @aijadugar | PR #1555 | @cipoklean | same file | `` |
| PR #1580 | @aijadugar | PR #1551 | @0xNexuz | same file | `` |
| PR #1580 | @aijadugar | PR #1546 | @Vedant817 | same file | `` |
| PR #1580 | @aijadugar | PR #1545 | @ygxio | same file | `` |
| PR #1580 | @aijadugar | PR #1499 | @saurav-shakya | same file | `` |
| PR #1580 | @aijadugar | PR #1485 | @cipoklean | same function | `ensure_node, LocalHydraDBStore.initialize` |
| PR #1580 | @aijadugar | PR #1457 | @adityamishra-hydradb | same file | `` |
| PR #1580 | @aijadugar | PR #1455 | @adityamishra-hydradb | same function | `migrate_graph, _launch, ensure_node` |
| PR #1580 | @aijadugar | PR #1450 | @Vaibhaav-Tiwari | call edge | `migrate_graph <-> build_parser` |
| PR #1580 | @aijadugar | PR #1362 | @Vedant817 | call edge | `migrate_graph <-> _build_store, migrate_graph <-> check_settings, migrateGraph <-> buildParser, migrateGraph <-> buildStore, migrateGraph <-> checkSettings` |
| PR #1580 | @aijadugar | PR #824 | @jaywyawhare | call edge | `migrate_graph <-> _default_store_path` |
| PR #1581 | @debojyoti10CC | PR #1579 | @debojyoti10CC | call edge | `_routes <-> _template, routesOf <-> template` |
| PR #1581 | @debojyoti10CC | PR #1578 | @debojyoti10CC | call edge | `_routes <-> _methods, routesOf <-> methods` |
| PR #1581 | @debojyoti10CC | PR #1487 | @debojyoti10CC | same function | `_routes, routesOf` |
| PR #1582 | @adityamishra-hydradb | PR #1479 | @sumeethofficial-svg | same function | `read_commits, readCommits` |
| PR #1583 | @sahilahmed21 | PR #1479 | @sumeethofficial-svg | call edge | `mask_uri <-> read_commits, maskUri <-> readCommits` |
| PR #1583 | @sahilahmed21 | PR #1457 | @adityamishra-hydradb | call edge | `mask_uri <-> KuzuStore.__init__, summarize_error <-> _LibraryEmbedder.embed` |
| PR #1583 | @sahilahmed21 | PR #1455 | @adityamishra-hydradb | call edge | `mask_uri <-> migrate_graph` |
| PR #1589 | @sahilahmed21 | PR #1539 | @PrathamS1 | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1525 | @wolf1276 | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1479 | @sumeethofficial-svg | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1439 | @Sarcastic-Soul | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1430 | @Vedant817 | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1429 | @Vedant817 | same file | `` |
| PR #1589 | @sahilahmed21 | PR #1427 | @Vedant817 | same file | `` |
| PR #1590 | @thebhavye | PR #1574 | @vaibhav4046 | same function | `_terms, terms` |
| PR #1590 | @thebhavye | PR #1533 | @sahilahmed21 | same function | `_terms, terms` |
| PR #1591 | @thebhavye | PR #1589 | @sahilahmed21 | same file | `` |
| PR #1591 | @thebhavye | PR #1576 | @batmnnn | call edge | `SelfGraph.checkAnswerable <-> checkAnswerable` |
| PR #1591 | @thebhavye | PR #1574 | @vaibhav4046 | same file | `` |
| PR #1591 | @thebhavye | PR #1539 | @PrathamS1 | same file | `` |
| PR #1591 | @thebhavye | PR #1538 | @Vedant817 | same function | `SelfGraph.checkAnswerable` |
| PR #1591 | @thebhavye | PR #1533 | @sahilahmed21 | same file | `` |
| PR #1591 | @thebhavye | PR #1524 | @wolf1276 | same function | `findPath, listNeighbors` |
| PR #1591 | @thebhavye | PR #1479 | @sumeethofficial-svg | same file | `` |
| PR #1591 | @thebhavye | PR #1450 | @Vaibhaav-Tiwari | same function | `Relations.list` |
| PR #1591 | @thebhavye | PR #1439 | @Sarcastic-Soul | call edge | `SelfGraph.__init__ <-> as_input` |
| PR #1591 | @thebhavye | PR #1430 | @Vedant817 | same file | `` |
| PR #1591 | @thebhavye | PR #1429 | @Vedant817 | same file | `` |
| PR #1591 | @thebhavye | PR #1428 | @Vedant817 | same file | `` |
| PR #1591 | @thebhavye | PR #1427 | @Vedant817 | same file | `` |
| PR #1591 | @thebhavye | PR #1425 | @Vedant817 | same file | `` |
| PR #1591 | @thebhavye | PR #1362 | @Vedant817 | call edge | `SelfGraph.checkAnswerable <-> buildParser, SelfGraph.suggestSchema <-> buildParser` |
| PR #1591 | @thebhavye | PR #824 | @jaywyawhare | call edge | `readAt <-> cypherNotes` |
| PR #1593 | @kunalgoesbyken | PR #1591 | @thebhavye | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1589 | @sahilahmed21 | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1539 | @PrathamS1 | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1479 | @sumeethofficial-svg | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1450 | @Vaibhaav-Tiwari | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1439 | @Sarcastic-Soul | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1430 | @Vedant817 | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1429 | @Vedant817 | same file | `` |
| PR #1593 | @kunalgoesbyken | PR #1427 | @Vedant817 | same file | `` |
| PR #1602 | @thebhavye | PR #1589 | @sahilahmed21 | same file | `` |
| PR #1602 | @thebhavye | PR #1525 | @wolf1276 | same file | `` |
| PR #1602 | @thebhavye | PR #1439 | @Sarcastic-Soul | call edge | `mergeEntities <-> parseOrThrow, unmerge <-> parseOrThrow` |
