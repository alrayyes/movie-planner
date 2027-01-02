# Changelog

## [1.44.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.43.1...movie-planner-v1.44.0) (2027-01-02)


### Features

* add sync push --overwrite ([#717](https://github.com/alrayyes/movie-planner/issues/717)) ([3a2af11](https://github.com/alrayyes/movie-planner/commit/3a2af117471b8df5c1fb8a5d8538cb0d536fd332))

## [1.43.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.43.0...movie-planner-v1.43.1) (2027-01-02)


### Bug Fixes

* skip deeply nested mail instead of crashing ([#712](https://github.com/alrayyes/movie-planner/issues/712)) ([40fb636](https://github.com/alrayyes/movie-planner/commit/40fb636f538d4edce9b0865366cbbbf920b36646))

## [1.43.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.42.1...movie-planner-v1.43.0) (2027-01-02)


### Features

* add sync pull --overwrite ([#710](https://github.com/alrayyes/movie-planner/issues/710)) ([a5b6809](https://github.com/alrayyes/movie-planner/commit/a5b68096ab68d7fee790ac9c4bf0380024c97564))

## [1.42.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.42.0...movie-planner-v1.42.1) (2027-01-02)


### Bug Fixes

* a venue detail set again is no longer cleared ([#708](https://github.com/alrayyes/movie-planner/issues/708)) ([9842d3d](https://github.com/alrayyes/movie-planner/commit/9842d3d02003a82457f9fc19341da8ca7bbad7fe))
* keep mail with an empty Message-ID ([#711](https://github.com/alrayyes/movie-planner/issues/711)) ([69ae5c8](https://github.com/alrayyes/movie-planner/commit/69ae5c8edc7423e9e9bcd7319cbb73c68f451cc9))

## [1.42.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.7...movie-planner-v1.42.0) (2027-01-02)


### Features

* link sync pull events by date and title ([#703](https://github.com/alrayyes/movie-planner/issues/703)) ([08c6f38](https://github.com/alrayyes/movie-planner/commit/08c6f389e320f5b6b6f23e25e3599e3c54aaa6a4))


### Bug Fixes

* read back every detail a push writes ([#705](https://github.com/alrayyes/movie-planner/issues/705)) ([adfe68e](https://github.com/alrayyes/movie-planner/commit/adfe68eabb3226586ee72016791815d677b7827d))

## [1.41.7](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.6...movie-planner-v1.41.7) (2027-01-02)


### Bug Fixes

* skip and name mail that can't be read ([#695](https://github.com/alrayyes/movie-planner/issues/695)) ([0f68daf](https://github.com/alrayyes/movie-planner/commit/0f68daf00b9a53f1e21499e385a348627d4ae5df))

## [1.41.6](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.5...movie-planner-v1.41.6) (2027-01-02)


### Bug Fixes

* stop mail clients crashing on odd mail ([#693](https://github.com/alrayyes/movie-planner/issues/693)) ([2e7bc60](https://github.com/alrayyes/movie-planner/commit/2e7bc60b55afcc99ef8e57465226a0fa53b0d65c))

## [1.41.5](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.4...movie-planner-v1.41.5) (2027-01-02)


### Bug Fixes

* parse bookings at Tuschinski ([#688](https://github.com/alrayyes/movie-planner/issues/688)) ([be098ee](https://github.com/alrayyes/movie-planner/commit/be098ee98b31d10efd0f5c721259cecf2e56af38)), refs [#685](https://github.com/alrayyes/movie-planner/issues/685)

## [1.41.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.3...movie-planner-v1.41.4) (2027-01-02)


### Bug Fixes

* reject a long non-booking mail quickly ([#686](https://github.com/alrayyes/movie-planner/issues/686)) ([dfcf3ce](https://github.com/alrayyes/movie-planner/commit/dfcf3cee4f6c15daef3abcff439923f78e09aff5)), refs [#682](https://github.com/alrayyes/movie-planner/issues/682)

## [1.41.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.2...movie-planner-v1.41.3) (2027-01-02)


### Bug Fixes

* read the room type from real Pathé mails ([#684](https://github.com/alrayyes/movie-planner/issues/684)) ([854f258](https://github.com/alrayyes/movie-planner/commit/854f258f5ae62665cf2621dba10f763c85e3b045))

## [1.41.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.1...movie-planner-v1.41.2) (2027-01-02)


### Bug Fixes

* clear the web app's copy of a cleared value ([#680](https://github.com/alrayyes/movie-planner/issues/680)) ([61a8a5a](https://github.com/alrayyes/movie-planner/commit/61a8a5add110f4329d6fafea81241f64a5c805f1))

## [1.41.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.41.0...movie-planner-v1.41.1) (2027-01-02)


### Bug Fixes

* verify the IMAP server's certificate ([#677](https://github.com/alrayyes/movie-planner/issues/677)) ([a155f05](https://github.com/alrayyes/movie-planner/commit/a155f058827d7246db93d774fdac397a8ee0949a))

## [1.41.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.40.0...movie-planner-v1.41.0) (2027-01-01)


### Features

* **sync:** carry web app notes and ratings both ways ([#672](https://github.com/alrayyes/movie-planner/issues/672)) ([3a2fca6](https://github.com/alrayyes/movie-planner/commit/3a2fca614bb8c1fa95c29e967671471c8dd10587))

## [1.40.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.39.2...movie-planner-v1.40.0) (2027-01-01)


### Features

* fill the room type from Pathé confirmations ([#666](https://github.com/alrayyes/movie-planner/issues/666)) ([86249fd](https://github.com/alrayyes/movie-planner/commit/86249fd63b1f85a63341899160b9d24c3e3a6e32))
* show an unexpected error as one sentence ([#662](https://github.com/alrayyes/movie-planner/issues/662)) ([f294717](https://github.com/alrayyes/movie-planner/commit/f29471745b993b622a79ee1c322da02f28df3fcc))


### Documentation

* stop citing tickets in docs and help ([#667](https://github.com/alrayyes/movie-planner/issues/667)) ([fca295e](https://github.com/alrayyes/movie-planner/commit/fca295e94ca549c48545bb356cbf24416b138a8a))

## [1.39.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.39.1...movie-planner-v1.39.2) (2027-01-01)


### Documentation

* write down the test tiers for agents ([#663](https://github.com/alrayyes/movie-planner/issues/663)) ([a23d89f](https://github.com/alrayyes/movie-planner/commit/a23d89f63f47085296160dd2fbd5b5ad516718c1))

## [1.39.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.39.0...movie-planner-v1.39.1) (2027-01-01)


### Bug Fixes

* show the entry when a poster lookup fails ([#659](https://github.com/alrayyes/movie-planner/issues/659)) ([c520c3a](https://github.com/alrayyes/movie-planner/commit/c520c3a455fc2d79c8a25993a123430fb1f811d1))


### Documentation

* redraw the help screenshot without paths ([#657](https://github.com/alrayyes/movie-planner/issues/657)) ([41f6063](https://github.com/alrayyes/movie-planner/commit/41f6063ca0f627b79994518281f2ce564638f3e7))

## [1.39.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.38.3...movie-planner-v1.39.0) (2027-01-01)


### Features

* read api keys and passwords from a command ([#654](https://github.com/alrayyes/movie-planner/issues/654)) ([327b895](https://github.com/alrayyes/movie-planner/commit/327b8955dfe1d2cdc085c42bf4654460b0836133))


### Bug Fixes

* keep api keys out of http error messages ([#656](https://github.com/alrayyes/movie-planner/issues/656)) ([af35dbd](https://github.com/alrayyes/movie-planner/commit/af35dbd40c1cf59b53d682a0de0bc84fe492339e))

## [1.38.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.38.2...movie-planner-v1.38.3) (2027-01-01)


### Bug Fixes

* keep web app properties on push ([#647](https://github.com/alrayyes/movie-planner/issues/647)) ([f342de3](https://github.com/alrayyes/movie-planner/commit/f342de3426cc9ecbaa68ae4f8f9005b8e2436cad))

## [1.38.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.38.1...movie-planner-v1.38.2) (2027-01-01)


### Bug Fixes

* **deps:** bump python from `416f0db` to `4d84f2a` ([#639](https://github.com/alrayyes/movie-planner/issues/639)) ([18d429b](https://github.com/alrayyes/movie-planner/commit/18d429b8681d51941a8163433f90dab79180b1b7))
* escape the text in X- properties ([#635](https://github.com/alrayyes/movie-planner/issues/635)) ([4d11995](https://github.com/alrayyes/movie-planner/commit/4d11995f3e00afe0478a489385066fe59e7479f1))
* give Nix and AUR the released version ([#638](https://github.com/alrayyes/movie-planner/issues/638)) ([b6f7407](https://github.com/alrayyes/movie-planner/commit/b6f740773f02014f3874aa67fac09b23dbe217a8))

## [1.38.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.38.0...movie-planner-v1.38.1) (2027-01-01)


### Bug Fixes

* **deps:** bump the python-dependencies group with 5 updates ([#622](https://github.com/alrayyes/movie-planner/issues/622)) ([8f3b8a9](https://github.com/alrayyes/movie-planner/commit/8f3b8a9c9651c8f20c9429e26a192f8b1cb07561))

## [1.38.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.20...movie-planner-v1.38.0) (2027-01-01)


### Features

* record the room type of a viewing ([#615](https://github.com/alrayyes/movie-planner/issues/615)) ([de1bf3b](https://github.com/alrayyes/movie-planner/commit/de1bf3b1a60637fd47894bb6c3a4e29c5143c536)), refs [#616](https://github.com/alrayyes/movie-planner/issues/616)

## [1.37.20](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.19...movie-planner-v1.37.20) (2027-01-01)


### Bug Fixes

* **ci:** merge Dependabot pull requests with RELEASE_TOKEN ([#601](https://github.com/alrayyes/movie-planner/issues/601)) ([a31992d](https://github.com/alrayyes/movie-planner/commit/a31992d09a6fd50995bf4fd2ae1f9826e05c54c8))

## [1.37.19](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.18...movie-planner-v1.37.19) (2026-12-25)


### Bug Fixes

* drop the unused questionary dependency ([#595](https://github.com/alrayyes/movie-planner/issues/595)) ([f143ea7](https://github.com/alrayyes/movie-planner/commit/f143ea7b939305bd5c91b0615ca1b6ab69f3952b)), refs [#594](https://github.com/alrayyes/movie-planner/issues/594)

## [1.37.18](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.17...movie-planner-v1.37.18) (2026-12-25)


### Bug Fixes

* **deps:** bump pygments from 2.21.0 to 2.21.1 in the python-dependencies group ([#583](https://github.com/alrayyes/movie-planner/issues/583)) ([9c53a42](https://github.com/alrayyes/movie-planner/commit/9c53a42c4cbba60c7453933bab6040052e308965))
* **deps:** bump qh3 from 1.9.4 to 2.1.2 ([#585](https://github.com/alrayyes/movie-planner/issues/585)) ([34637be](https://github.com/alrayyes/movie-planner/commit/34637beb8c8e5392d8dd63ae580dfc9c7af18249))
* **deps:** bump x-wr-timezone from 2.0.1 to 3.0.0 ([#584](https://github.com/alrayyes/movie-planner/issues/584)) ([a21112f](https://github.com/alrayyes/movie-planner/commit/a21112fed00248159f3445808ce582dfa6b6aa69))
* keep development tools out of the frozen binary ([#587](https://github.com/alrayyes/movie-planner/issues/587)) ([43bb59f](https://github.com/alrayyes/movie-planner/commit/43bb59f367aa80ad1e43b153bed08c8eafd6e8c2))

## [1.37.17](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.16...movie-planner-v1.37.17) (2026-12-25)


### Bug Fixes

* **deps:** bump libcst from 1.9.0 to 1.10.0 in the python-dependencies group across 1 directory ([#578](https://github.com/alrayyes/movie-planner/issues/578)) ([9dec271](https://github.com/alrayyes/movie-planner/commit/9dec271c587024c268f78e9da36ead0f0bad8213))
* **deps:** bump python-dateutil from 2.9.0.post0 to 4.0.0 ([#577](https://github.com/alrayyes/movie-planner/issues/577)) ([6cda46d](https://github.com/alrayyes/movie-planner/commit/6cda46d91cef73b9ce8f70d95bd08b50961a6656))
* **deps:** bump the python-dependencies group with 43 updates ([#575](https://github.com/alrayyes/movie-planner/issues/575)) ([7700bbf](https://github.com/alrayyes/movie-planner/commit/7700bbf979e3e34da046528d2ec6fa957a725009))

## [1.37.16](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.15...movie-planner-v1.37.16) (2026-12-22)


### Bug Fixes

* **deps:** bump rapidfuzz from 3.14.7 to 4.0.0 ([#560](https://github.com/alrayyes/movie-planner/issues/560)) ([26c6c48](https://github.com/alrayyes/movie-planner/commit/26c6c48aead02df2d56d1640ad7288042d0acb87))
* **deps:** bump the python-dependencies group across 1 directory with 5 updates ([#562](https://github.com/alrayyes/movie-planner/issues/562)) ([44ae7a6](https://github.com/alrayyes/movie-planner/commit/44ae7a6ce8e6d2dc8fa081786f5fa0935b866695))

## [1.37.15](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.14...movie-planner-v1.37.15) (2026-12-19)


### Bug Fixes

* **build:** allow uv-build 0.14 ([#554](https://github.com/alrayyes/movie-planner/issues/554)) ([f83677c](https://github.com/alrayyes/movie-planner/commit/f83677c245219786374d97717347f4c5e6c6ee20)), closes [#553](https://github.com/alrayyes/movie-planner/issues/553) [#407](https://github.com/alrayyes/movie-planner/issues/407)

## [1.37.14](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.13...movie-planner-v1.37.14) (2026-12-18)


### Documentation

* **ci:** say why each fetch-depth: 0 needs history ([#551](https://github.com/alrayyes/movie-planner/issues/551)) ([add098c](https://github.com/alrayyes/movie-planner/commit/add098c9ad6fe69c767d6146bbd845522fb01422))

## [1.37.13](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.12...movie-planner-v1.37.13) (2026-12-18)


### Bug Fixes

* **deps:** bump the python-dependencies group with 2 updates ([#545](https://github.com/alrayyes/movie-planner/issues/545)) ([65208ce](https://github.com/alrayyes/movie-planner/commit/65208ce9be18907c100353bfc8bc4dd0fc5f82c8))

## [1.37.12](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.11...movie-planner-v1.37.12) (2026-12-09)


### Bug Fixes

* **deps:** bump filelock from 4.2.1 to 4.3.0 ([#538](https://github.com/alrayyes/movie-planner/issues/538)) ([f4c8c79](https://github.com/alrayyes/movie-planner/commit/f4c8c79f4cb3f0cf38e2f1e58fde7f42f5a6afe3))
* **deps:** bump the python-dependencies group across 1 directory with 3 updates ([#540](https://github.com/alrayyes/movie-planner/issues/540)) ([725d7a2](https://github.com/alrayyes/movie-planner/commit/725d7a24de292f00ede558457332fd28dc4df621))

## [1.37.11](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.10...movie-planner-v1.37.11) (2026-12-02)


### Bug Fixes

* **nix:** relax the httpx pin to nixpkgs' version ([#531](https://github.com/alrayyes/movie-planner/issues/531)) ([6a091ad](https://github.com/alrayyes/movie-planner/commit/6a091ad86a0c8390f56b4a0c5cc02ce3458b3f7a)), closes [#530](https://github.com/alrayyes/movie-planner/issues/530)

## [1.37.10](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.9...movie-planner-v1.37.10) (2026-12-02)


### Bug Fixes

* **deps-dev:** bump mutmut ([#527](https://github.com/alrayyes/movie-planner/issues/527)) ([9cb4842](https://github.com/alrayyes/movie-planner/commit/9cb4842a538576a36368e775dee4d297f37bc784))

## [1.37.9](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.8...movie-planner-v1.37.9) (2026-12-01)


### Bug Fixes

* **deps:** bump the python-dependencies group with 3 updates ([#517](https://github.com/alrayyes/movie-planner/issues/517)) ([ae560a2](https://github.com/alrayyes/movie-planner/commit/ae560a2df978b2354a4cd34354e641ff0eb499d9))
* **deps:** bump the python-dependencies group with 4 updates ([#521](https://github.com/alrayyes/movie-planner/issues/521)) ([6b7e685](https://github.com/alrayyes/movie-planner/commit/6b7e6854d5a08498a81bceaecba0ec6485fa9d9f))

## [1.37.8](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.7...movie-planner-v1.37.8) (2026-11-19)


### Bug Fixes

* **aur:** drop the bundled calendaring_config wheel ([#514](https://github.com/alrayyes/movie-planner/issues/514)) ([5daf646](https://github.com/alrayyes/movie-planner/commit/5daf6469a327b5f289894aa01201dca3181e32c6)), closes [#513](https://github.com/alrayyes/movie-planner/issues/513)
* **deps:** bump dnspython from 2.9.1 to 2.9.2 ([#512](https://github.com/alrayyes/movie-planner/issues/512)) ([d56c78d](https://github.com/alrayyes/movie-planner/commit/d56c78d2893cbe6772fc2a4395cc46a1ac13bcd6))

## [1.37.7](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.6...movie-planner-v1.37.7) (2026-11-16)


### Bug Fixes

* **deps:** bump the python-dependencies group with 2 updates ([#508](https://github.com/alrayyes/movie-planner/issues/508)) ([4ac18cc](https://github.com/alrayyes/movie-planner/commit/4ac18cc0d5c54aba25aabf076b1b49f70cc1f629))

## [1.37.6](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.5...movie-planner-v1.37.6) (2026-11-09)


### Bug Fixes

* **aur:** bundle calendaring_config so the package builds for users ([#502](https://github.com/alrayyes/movie-planner/issues/502)) ([aa548b9](https://github.com/alrayyes/movie-planner/commit/aa548b99aa2b55b6990eee21753ddcc31fe594fb)), closes [#491](https://github.com/alrayyes/movie-planner/issues/491)
* **deps-dev:** bump the python-dependencies group with 2 updates ([#501](https://github.com/alrayyes/movie-planner/issues/501)) ([6735f1c](https://github.com/alrayyes/movie-planner/commit/6735f1cd04388e8dd3e48a8a5ef402fdaef00e73))

## [1.37.5](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.4...movie-planner-v1.37.5) (2026-11-02)


### Bug Fixes

* **ci:** scan main with a frozen sync ([#498](https://github.com/alrayyes/movie-planner/issues/498)) ([c780c99](https://github.com/alrayyes/movie-planner/commit/c780c999efa58ddf617c925d70882ef6d8e2e814)), closes [#497](https://github.com/alrayyes/movie-planner/issues/497)

## [1.37.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.3...movie-planner-v1.37.4) (2026-11-02)


### Bug Fixes

* **deps:** bump filelock from 3.32.4 to 4.2.1 ([#487](https://github.com/alrayyes/movie-planner/issues/487)) ([a806f57](https://github.com/alrayyes/movie-planner/commit/a806f57c96fb3a7eeb0f152091d325d2cca2d24a))

## [1.37.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.2...movie-planner-v1.37.3) (2026-11-02)


### Bug Fixes

* **ci:** audit release PRs with a frozen sync ([#495](https://github.com/alrayyes/movie-planner/issues/495)) ([6bbd556](https://github.com/alrayyes/movie-planner/commit/6bbd5564c3a35de8d6d42dd4aa72fc7fb1d53ef8)), closes [#494](https://github.com/alrayyes/movie-planner/issues/494)
* **ci:** build calendaring-config for the AUR job ([#492](https://github.com/alrayyes/movie-planner/issues/492)) ([949ed0d](https://github.com/alrayyes/movie-planner/commit/949ed0d16f24964abb734c48d6658f89bf939dd8)), closes [#491](https://github.com/alrayyes/movie-planner/issues/491)
* **deps:** bump certifi from 2026.10.18 to 2026.10.23 ([#489](https://github.com/alrayyes/movie-planner/issues/489)) ([0cc105b](https://github.com/alrayyes/movie-planner/commit/0cc105baf1219ba9b0d7d28bc9798178ea8e25f0))
* **deps:** bump certifi from 2026.7.22 to 2026.10.18 ([#486](https://github.com/alrayyes/movie-planner/issues/486)) ([3b2c84d](https://github.com/alrayyes/movie-planner/commit/3b2c84d5ce2b1e7538ff8109180648ae122666fd))
* **deps:** bump dnspython from 2.8.0 to 2.9.0 ([#484](https://github.com/alrayyes/movie-planner/issues/484)) ([cd8745c](https://github.com/alrayyes/movie-planner/commit/cd8745c49921c3997381dc0cb91b3990555f8e40))
* **deps:** bump dnspython from 2.9.0 to 2.9.1 ([#488](https://github.com/alrayyes/movie-planner/issues/488)) ([3f2534a](https://github.com/alrayyes/movie-planner/commit/3f2534a1f92bbc90089b8d18aa4c7d3774c21477))
* **deps:** bump msgpack from 1.2.2 to 1.2.3 ([#485](https://github.com/alrayyes/movie-planner/issues/485)) ([bb6f3f5](https://github.com/alrayyes/movie-planner/commit/bb6f3f56040db03f8cfe1b60b125aaf62a0f247e))
* **deps:** bump setuptools from 84.0.0 to 84.1.0 ([#483](https://github.com/alrayyes/movie-planner/issues/483)) ([de5057a](https://github.com/alrayyes/movie-planner/commit/de5057ac9d114211a1ada8ccc7059d13d7eeb4d5))
* **deps:** bump setuptools from 84.1.0 to 84.2.1 ([#490](https://github.com/alrayyes/movie-planner/issues/490)) ([85f3966](https://github.com/alrayyes/movie-planner/commit/85f3966c4c8b50fc8f9d3fd468e06f55fca9fc76))
* **deps:** bump the python-dependencies group with 2 updates ([#479](https://github.com/alrayyes/movie-planner/issues/479)) ([ddc1679](https://github.com/alrayyes/movie-planner/commit/ddc1679cbdb5e7e55e3b90e5cd1eabd3335681ed))
* **deps:** bump the python-dependencies group with 4 updates ([#476](https://github.com/alrayyes/movie-planner/issues/476)) ([e8cd444](https://github.com/alrayyes/movie-planner/commit/e8cd44446f26357f64ee5d9bec651820adeba51c))
* **deps:** bump the python-dependencies group with 5 updates ([#481](https://github.com/alrayyes/movie-planner/issues/481)) ([0fe4a91](https://github.com/alrayyes/movie-planner/commit/0fe4a91af3497f24380c33548d64393d01c5575e))

## [1.37.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.1...movie-planner-v1.37.2) (2026-10-15)


### Bug Fixes

* **ci:** run release-auto-merge when the autorelease label is added ([#466](https://github.com/alrayyes/movie-planner/issues/466)) ([1bf07cd](https://github.com/alrayyes/movie-planner/commit/1bf07cdc49757bd8756ae10c180ac5a19318e48f)), closes [#465](https://github.com/alrayyes/movie-planner/issues/465)

## [1.37.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.37.0...movie-planner-v1.37.1) (2026-10-14)


### Bug Fixes

* **update:** drop the OMDb answered-incomplete note when the match changes ([#462](https://github.com/alrayyes/movie-planner/issues/462)) ([4ce4b94](https://github.com/alrayyes/movie-planner/commit/4ce4b94a9d56503e38169454980315d8cbea891b))

## [1.37.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.36.1...movie-planner-v1.37.0) (2026-10-14)


### Features

* **sync:** leave titles OMDb answered without completing out of refresh ([#459](https://github.com/alrayyes/movie-planner/issues/459)) ([8816de8](https://github.com/alrayyes/movie-planner/commit/8816de8ab704a45d0c58a8173435820d1a73f4df)), closes [#458](https://github.com/alrayyes/movie-planner/issues/458)

## [1.36.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.36.0...movie-planner-v1.36.1) (2026-10-14)


### Bug Fixes

* **omdb:** tell a refused request from a title OMDb doesn't know ([#456](https://github.com/alrayyes/movie-planner/issues/456)) ([50932da](https://github.com/alrayyes/movie-planner/commit/50932da6493e782d8a3335ef6b1c33956ca03bb2))

## [1.36.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.35.1...movie-planner-v1.36.0) (2026-10-14)


### Features

* **import:** read each row's venue city, country, address and coordinates ([#453](https://github.com/alrayyes/movie-planner/issues/453)) ([eb2d1fa](https://github.com/alrayyes/movie-planner/commit/eb2d1faebbe8aba5c3bdb891801369897607eae5))

## [1.35.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.35.0...movie-planner-v1.35.1) (2026-10-14)


### Bug Fixes

* **omdb:** refresh an entry from its own IMDb ID, not by looking the title up ([#450](https://github.com/alrayyes/movie-planner/issues/450)) ([59a0285](https://github.com/alrayyes/movie-planner/commit/59a0285786b3eb6463b7e404baceec8f3da0c49a))

## [1.35.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.34.0...movie-planner-v1.35.0) (2026-10-14)


### Features

* **export:** carry the synopsis and OMDb/TMDb extras through export and import ([#444](https://github.com/alrayyes/movie-planner/issues/444)) ([bf8d51b](https://github.com/alrayyes/movie-planner/commit/bf8d51bc0c8c677e904f6ce6d3ab291ba72f9344))

## [1.34.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.33.2...movie-planner-v1.34.0) (2026-10-14)


### Features

* **export:** write each venue's city, country, address and coordinates ([#441](https://github.com/alrayyes/movie-planner/issues/441)) ([a81f5b6](https://github.com/alrayyes/movie-planner/commit/a81f5b6dfb77cbe00a4312c2689124b07c196f98))

## [1.33.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.33.1...movie-planner-v1.33.2) (2026-10-13)


### Bug Fixes

* **venues:** keep a field cleared on a known venue cleared ([#434](https://github.com/alrayyes/movie-planner/issues/434)) ([b010f5c](https://github.com/alrayyes/movie-planner/commit/b010f5c04d9aa63cb93bacd7c6ed1b39e0be8761))

## [1.33.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.33.0...movie-planner-v1.33.1) (2026-10-13)


### Bug Fixes

* **venues:** update a venue's calendar events over one connection ([#437](https://github.com/alrayyes/movie-planner/issues/437)) ([3bce35a](https://github.com/alrayyes/movie-planner/commit/3bce35ad432d55853f2d4f5fc14574f678e057d2))

## [1.33.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.32.0...movie-planner-v1.33.0) (2026-10-13)


### Features

* **import:** read an IMDb ratings.csv with --medium ([#430](https://github.com/alrayyes/movie-planner/issues/430)) ([d53394f](https://github.com/alrayyes/movie-planner/commit/d53394f6d5bead707e3142fef40f0ccb082f7770))

## [1.32.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.31.0...movie-planner-v1.32.0) (2026-10-13)


### Features

* **import:** read a Letterboxd diary.csv with --medium ([#428](https://github.com/alrayyes/movie-planner/issues/428)) ([f012284](https://github.com/alrayyes/movie-planner/commit/f012284599a2352ec5c1bf8c70c9790a018c17ef))
* **locations:** add venues edit for a venue's address, chain and coordinates ([#431](https://github.com/alrayyes/movie-planner/issues/431)) ([802b959](https://github.com/alrayyes/movie-planner/commit/802b9596722a6d863c7014c9e1a0f1b0aad7d3fc))

## [1.31.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.30.0...movie-planner-v1.31.0) (2026-10-13)


### Features

* **list:** filter by title, venue, director, actor, genre, year and rated ([#426](https://github.com/alrayyes/movie-planner/issues/426)) ([c1a8d51](https://github.com/alrayyes/movie-planner/commit/c1a8d517090962321ccd9182b5f7b27ad3a66d16))

## [1.30.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.29.2...movie-planner-v1.30.0) (2026-10-13)


### Features

* **export:** add an export command that writes the web app's import-shaped JSON ([#424](https://github.com/alrayyes/movie-planner/issues/424)) ([73981b5](https://github.com/alrayyes/movie-planner/commit/73981b55344d924033d42716174fa357c5c57691))

## [1.29.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.29.1...movie-planner-v1.29.2) (2026-10-13)


### Bug Fixes

* **deps-dev:** bump the python-dependencies group with 2 updates ([#422](https://github.com/alrayyes/movie-planner/issues/422)) ([18f48dc](https://github.com/alrayyes/movie-planner/commit/18f48dcb997dc0b8cb7ade4643f060f6b72e20ba))
* **import:** skip a blank-medium row with a uid as a duplicate, not a failure ([#423](https://github.com/alrayyes/movie-planner/issues/423)) ([a01951c](https://github.com/alrayyes/movie-planner/commit/a01951cb167bc1410dd65cb936ae9063e5ab3888)), closes [#410](https://github.com/alrayyes/movie-planner/issues/410)

## [1.29.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.29.0...movie-planner-v1.29.1) (2026-10-13)


### Bug Fixes

* **import:** skip a blank-medium row with a uid as a duplicate, not a failure ([3ee358f](https://github.com/alrayyes/movie-planner/commit/3ee358fbf026f404ba84f004d0888a88c2104c25)), closes [#410](https://github.com/alrayyes/movie-planner/issues/410)

## [1.29.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.7...movie-planner-v1.29.0) (2026-10-12)


### Features

* add a purge command that deletes every calendar event ([#406](https://github.com/alrayyes/movie-planner/issues/406)) ([9196c96](https://github.com/alrayyes/movie-planner/commit/9196c962f1ea8e1ef2fcbcc4bdec0bcb8613aca6)), closes [#405](https://github.com/alrayyes/movie-planner/issues/405)


### Bug Fixes

* **build:** allow uv-build 0.13 ([#408](https://github.com/alrayyes/movie-planner/issues/408)) ([c4df382](https://github.com/alrayyes/movie-planner/commit/c4df382bc9cdfa38c7e1a364ebe6a8a9d5ca435b)), closes [#407](https://github.com/alrayyes/movie-planner/issues/407)
* **deps-dev:** bump types-jsonschema ([#403](https://github.com/alrayyes/movie-planner/issues/403)) ([053acf5](https://github.com/alrayyes/movie-planner/commit/053acf5121ab689d1bc815948a6631dc3249d2f7))
* **deps:** bump the python-dependencies group across 1 directory with 3 updates ([#402](https://github.com/alrayyes/movie-planner/issues/402)) ([d805381](https://github.com/alrayyes/movie-planner/commit/d805381dba7b12de6820b97a6385c722c46209aa))

## [1.28.7](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.6...movie-planner-v1.28.7) (2026-10-06)


### Documentation

* say why in CONTRIBUTING instead of citing tickets ([#395](https://github.com/alrayyes/movie-planner/issues/395)) ([4d5ce13](https://github.com/alrayyes/movie-planner/commit/4d5ce1377c27d1b74d4049b3b72a3867aec2a922))

## [1.28.6](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.5...movie-planner-v1.28.6) (2026-10-05)


### Bug Fixes

* **pull:** read a time with a zone as the machine zone's wall-clock time ([#392](https://github.com/alrayyes/movie-planner/issues/392)) ([8df5b5c](https://github.com/alrayyes/movie-planner/commit/8df5b5cad017f2c941478a45ad65d2ce8bed9545)), closes [#391](https://github.com/alrayyes/movie-planner/issues/391)

## [1.28.5](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.4...movie-planner-v1.28.5) (2026-10-05)


### Bug Fixes

* **ci:** stop a lockfile sync race skipping the publish jobs ([#389](https://github.com/alrayyes/movie-planner/issues/389)) ([7b8b6fe](https://github.com/alrayyes/movie-planner/commit/7b8b6fe77ce990fc0e57773b7921ea8216a3a2f8)), closes [#77](https://github.com/alrayyes/movie-planner/issues/77)

## [1.28.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.3...movie-planner-v1.28.4) (2026-10-05)


### Bug Fixes

* **deps-dev:** bump the python-dependencies group across 1 directory with 2 updates ([#378](https://github.com/alrayyes/movie-planner/issues/378)) ([56f32cf](https://github.com/alrayyes/movie-planner/commit/56f32cfea3cb4e760313bcc87f133bd6620d5bf1))

## [1.28.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.2...movie-planner-v1.28.3) (2026-10-05)


### Bug Fixes

* **lint:** keep full dependency versions in pyproject-fmt ([#384](https://github.com/alrayyes/movie-planner/issues/384)) ([aa11b6b](https://github.com/alrayyes/movie-planner/commit/aa11b6b144a2fe642225c037c7742ae0d0f842d1)), closes [#383](https://github.com/alrayyes/movie-planner/issues/383)

## [1.28.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.1...movie-planner-v1.28.2) (2026-10-05)


### Bug Fixes

* **deps-dev:** bump ruff in the python-dependencies group ([#377](https://github.com/alrayyes/movie-planner/issues/377)) ([0c209cf](https://github.com/alrayyes/movie-planner/commit/0c209cfd96ea5f8a0173c09851c794d7b1a065a1))
* **deps-dev:** bump the python-dependencies group with 2 updates ([#369](https://github.com/alrayyes/movie-planner/issues/369)) ([98dc6d0](https://github.com/alrayyes/movie-planner/commit/98dc6d00cea53b29d8b22b78d4b4a397ceaa17ea))
* **deps:** bump the python-dependencies group with 4 updates ([#374](https://github.com/alrayyes/movie-planner/issues/374)) ([30ca707](https://github.com/alrayyes/movie-planner/commit/30ca707f18e32be7173d6b2e1319071123b24e65))
* **deps:** bump urllib3 to 2.8.0 ([#381](https://github.com/alrayyes/movie-planner/issues/381)) ([78fa614](https://github.com/alrayyes/movie-planner/commit/78fa61469df34e8f55c62df2847d0d40ea6d142d)), closes [#380](https://github.com/alrayyes/movie-planner/issues/380)

## [1.28.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.28.0...movie-planner-v1.28.1) (2026-09-12)


### Bug Fixes

* **tests:** stop mail-import fetch tests writing import.json to repo root ([#367](https://github.com/alrayyes/movie-planner/issues/367)) ([d9cbd20](https://github.com/alrayyes/movie-planner/commit/d9cbd20b87e49b8e83b4f39cd774893bcd131765)), closes [#364](https://github.com/alrayyes/movie-planner/issues/364)

## [1.28.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.27.0...movie-planner-v1.28.0) (2026-09-12)


### Features

* **cli:** add --json output to list/show for external tooling ([#365](https://github.com/alrayyes/movie-planner/issues/365)) ([61da4ee](https://github.com/alrayyes/movie-planner/commit/61da4ee4357b1456a39867597649330d051e40de)), closes [#363](https://github.com/alrayyes/movie-planner/issues/363)

## [1.27.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.11...movie-planner-v1.27.0) (2026-09-09)


### Features

* **http:** send a movie-planner/&lt;version&gt; User-Agent on every outgoing request ([#358](https://github.com/alrayyes/movie-planner/issues/358)) ([9c09f18](https://github.com/alrayyes/movie-planner/commit/9c09f1896374a8d27c61284ecb2b294509ac1d3e)), closes [#357](https://github.com/alrayyes/movie-planner/issues/357)

## [1.26.11](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.10...movie-planner-v1.26.11) (2026-09-09)


### Documentation

* **openspec:** sync and archive add-imap-pathe-mail-import ([#354](https://github.com/alrayyes/movie-planner/issues/354)) ([13f1461](https://github.com/alrayyes/movie-planner/commit/13f1461f146189c4e343dba7cca7e4912b62f3de))

## [1.26.10](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.9...movie-planner-v1.26.10) (2026-09-09)


### Documentation

* **readme:** split Usage command details into docs/usage.md ([#352](https://github.com/alrayyes/movie-planner/issues/352)) ([3136d52](https://github.com/alrayyes/movie-planner/commit/3136d5293aab55dee5b2a358f7b83c12b8dc6feb))

## [1.26.9](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.8...movie-planner-v1.26.9) (2026-09-09)


### Bug Fixes

* **cli:** close cli.py mutmut gaps ([#349](https://github.com/alrayyes/movie-planner/issues/349)) ([11b4753](https://github.com/alrayyes/movie-planner/commit/11b4753fca5368bfe28b772a01435f783b5a2aa3)), closes [#290](https://github.com/alrayyes/movie-planner/issues/290)

## [1.26.8](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.7...movie-planner-v1.26.8) (2026-09-09)


### Bug Fixes

* **nix:** resync flake.lock with [#250](https://github.com/alrayyes/movie-planner/issues/250)'s caldav/rapidfuzz bumps ([#251](https://github.com/alrayyes/movie-planner/issues/251)) ([88dc141](https://github.com/alrayyes/movie-planner/commit/88dc141b1b6ff9e0e59739d1f5ea8bfdb00c95e5))

## [1.26.7](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.6...movie-planner-v1.26.7) (2026-09-09)


### Bug Fixes

* **display:** close display.py mutmut gaps ([#347](https://github.com/alrayyes/movie-planner/issues/347)) ([96792a5](https://github.com/alrayyes/movie-planner/commit/96792a5c26e0add992ebc908d03c44f2757db417)), closes [#297](https://github.com/alrayyes/movie-planner/issues/297)

## [1.26.6](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.5...movie-planner-v1.26.6) (2026-09-09)


### Bug Fixes

* **calendar-pull:** close calendar_pull.py mutmut gaps ([#345](https://github.com/alrayyes/movie-planner/issues/345)) ([2ceb359](https://github.com/alrayyes/movie-planner/commit/2ceb359f733aad16c3951f79427193fcaa509e90)), closes [#294](https://github.com/alrayyes/movie-planner/issues/294)
* **calendar-sync:** close calendar_sync.py mutmut gaps ([#343](https://github.com/alrayyes/movie-planner/issues/343)) ([69af02a](https://github.com/alrayyes/movie-planner/commit/69af02a34480d7bb5c2edc115e016e42c2ee3999)), closes [#292](https://github.com/alrayyes/movie-planner/issues/292)
* **omdb:** close omdb.py mutmut gaps ([#342](https://github.com/alrayyes/movie-planner/issues/342)) ([e952acf](https://github.com/alrayyes/movie-planner/commit/e952acf8d34565866869a238fc316ea7d2e09859)), closes [#293](https://github.com/alrayyes/movie-planner/issues/293)
* **venue-locations:** close venue_locations.py mutmut gaps ([#346](https://github.com/alrayyes/movie-planner/issues/346)) ([82a2b87](https://github.com/alrayyes/movie-planner/commit/82a2b8737c7529499dc5401ef3322572b2714353)), closes [#300](https://github.com/alrayyes/movie-planner/issues/300)

## [1.26.5](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.4...movie-planner-v1.26.5) (2026-09-09)


### Bug Fixes

* **store:** close store.py mutmut gaps ([#340](https://github.com/alrayyes/movie-planner/issues/340)) ([cdda2d3](https://github.com/alrayyes/movie-planner/commit/cdda2d3c8baa1f46faa0ea39ae682dbc55b82cde)), closes [#291](https://github.com/alrayyes/movie-planner/issues/291)

## [1.26.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.3...movie-planner-v1.26.4) (2026-09-09)


### Bug Fixes

* **pathe:** close pathe.py mutmut gaps ([#337](https://github.com/alrayyes/movie-planner/issues/337)) ([2ac587c](https://github.com/alrayyes/movie-planner/commit/2ac587c20be051f3c17e39aa9cbc0d82680f8e77)), closes [#298](https://github.com/alrayyes/movie-planner/issues/298)

## [1.26.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.2...movie-planner-v1.26.3) (2026-09-09)


### Bug Fixes

* **tmdb:** close tmdb.py mutmut gaps ([#334](https://github.com/alrayyes/movie-planner/issues/334)) ([cc4f18d](https://github.com/alrayyes/movie-planner/commit/cc4f18d7f90c7e8305c5554c42f33f3e32f7775f)), closes [#296](https://github.com/alrayyes/movie-planner/issues/296)

## [1.26.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.1...movie-planner-v1.26.2) (2026-09-09)


### Bug Fixes

* **config-file:** close config_file.py mutmut gaps ([#327](https://github.com/alrayyes/movie-planner/issues/327)) ([be66825](https://github.com/alrayyes/movie-planner/commit/be668259fc2b487528fc3a888be27072a2755c2f)), closes [#302](https://github.com/alrayyes/movie-planner/issues/302)
* **importers:** close importers.py mutmut gaps ([#332](https://github.com/alrayyes/movie-planner/issues/332)) ([36c4bd6](https://github.com/alrayyes/movie-planner/commit/36c4bd655c9e0e892ee6fba5645390ad03803b24)), closes [#295](https://github.com/alrayyes/movie-planner/issues/295)

## [1.26.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.26.0...movie-planner-v1.26.1) (2026-09-09)


### Bug Fixes

* **config:** close config.py mutmut gaps ([#328](https://github.com/alrayyes/movie-planner/issues/328)) ([55d576e](https://github.com/alrayyes/movie-planner/commit/55d576ee9e589dc811f212348c3d6decc3f94102)), closes [#301](https://github.com/alrayyes/movie-planner/issues/301)

## [1.26.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.25.4...movie-planner-v1.26.0) (2026-09-09)


### Features

* **cli:** add bug-report command with PII stripped ([#325](https://github.com/alrayyes/movie-planner/issues/325)) ([ff35b6c](https://github.com/alrayyes/movie-planner/commit/ff35b6c4b0e90ade57f16b1dbf09d4a858b723fb)), closes [#256](https://github.com/alrayyes/movie-planner/issues/256)

## [1.25.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.25.3...movie-planner-v1.25.4) (2026-09-08)


### Bug Fixes

* **mail-import:** close mail_import/cli.py mutmut gaps ([#323](https://github.com/alrayyes/movie-planner/issues/323)) ([df489c3](https://github.com/alrayyes/movie-planner/commit/df489c35072bdc6fa013d550201f4b2e959e13a6))

## [1.25.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.25.2...movie-planner-v1.25.3) (2026-09-08)


### Bug Fixes

* **mail-import:** close config.py mutmut gaps ([#322](https://github.com/alrayyes/movie-planner/issues/322)) ([425d080](https://github.com/alrayyes/movie-planner/commit/425d080ee50e91d70fd46d53410b447b327c42d7))
* **mail-import:** close maildir_client.py mutmut gaps ([#320](https://github.com/alrayyes/movie-planner/issues/320)) ([4488e29](https://github.com/alrayyes/movie-planner/commit/4488e29285a092cbd260ed38e3fa88f3cacdbb9b))

## [1.25.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.25.1...movie-planner-v1.25.2) (2026-09-08)


### Bug Fixes

* **mail-import:** close imap_client.py mutmut gaps ([#318](https://github.com/alrayyes/movie-planner/issues/318)) ([be25019](https://github.com/alrayyes/movie-planner/commit/be250199b37881706e8dddcdddc1ba495fb4d862))

## [1.25.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.25.0...movie-planner-v1.25.1) (2026-09-08)


### Bug Fixes

* **mail-import:** close mbox_client.py mutmut gaps ([#316](https://github.com/alrayyes/movie-planner/issues/316)) ([04fab14](https://github.com/alrayyes/movie-planner/commit/04fab14a83a25c27f7849222cc98d05a2c76870d))

## [1.25.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.24.3...movie-planner-v1.25.0) (2026-09-08)


### Features

* **tmdb:** enrich entries with full cast and other TMDb metadata ([#312](https://github.com/alrayyes/movie-planner/issues/312)) ([c040956](https://github.com/alrayyes/movie-planner/commit/c0409568cb9d18cc58a8782df703a6d28cf99193)), closes [#311](https://github.com/alrayyes/movie-planner/issues/311)


### Bug Fixes

* **sync-pull:** correctly parse venue name from a full-address LOCATION ([#315](https://github.com/alrayyes/movie-planner/issues/315)) ([189bb46](https://github.com/alrayyes/movie-planner/commit/189bb468867eddfa25f6492c14bef48856818030)), closes [#314](https://github.com/alrayyes/movie-planner/issues/314)

## [1.24.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.24.2...movie-planner-v1.24.3) (2026-09-08)


### Bug Fixes

* **mail-import:** close envelope.py and dispatch.py mutmut gaps ([#309](https://github.com/alrayyes/movie-planner/issues/309)) ([ddca0ef](https://github.com/alrayyes/movie-planner/commit/ddca0efdd44ef2a38998d98df242785585b19ff1))

## [1.24.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.24.1...movie-planner-v1.24.2) (2026-09-08)


### Documentation

* **testing:** correct the mutmut non-blocking rationale, track [#303](https://github.com/alrayyes/movie-planner/issues/303) ([#307](https://github.com/alrayyes/movie-planner/issues/307)) ([c06b3c9](https://github.com/alrayyes/movie-planner/commit/c06b3c900af5ee6645fd485dca051db4bdd412f6))

## [1.24.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.24.0...movie-planner-v1.24.1) (2026-09-08)


### Documentation

* **contributing:** scope real-setup verification to a small sample first ([#288](https://github.com/alrayyes/movie-planner/issues/288)) ([1b9a17b](https://github.com/alrayyes/movie-planner/commit/1b9a17b4152ff458a1d1df9a8f856e585da7bfdb))

## [1.24.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.23.1...movie-planner-v1.24.0) (2026-09-08)


### Features

* **calendar:** extend LOCATION to a full street address ([#284](https://github.com/alrayyes/movie-planner/issues/284)) ([bac1498](https://github.com/alrayyes/movie-planner/commit/bac14986909cd2dd1eabfd672ac7eec762c6ad76))

## [1.23.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.23.0...movie-planner-v1.23.1) (2026-09-07)


### Bug Fixes

* **sync:** make push_new crash-safe against calendar-create/local-save interruption ([#246](https://github.com/alrayyes/movie-planner/issues/246)) ([#280](https://github.com/alrayyes/movie-planner/issues/280)) ([1ab7fe5](https://github.com/alrayyes/movie-planner/commit/1ab7fe54995670bf8d9fbcce099de005d53a6469))

## [1.23.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.22.0...movie-planner-v1.23.0) (2026-09-07)


### Features

* **store:** add a local activity log of the CLI's own actions ([#276](https://github.com/alrayyes/movie-planner/issues/276)) ([#278](https://github.com/alrayyes/movie-planner/issues/278)) ([6137dba](https://github.com/alrayyes/movie-planner/commit/6137dba05a7f0afb32d742826ec26b1e89b2dcbe))

## [1.22.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.21.0...movie-planner-v1.22.0) (2026-09-07)


### Features

* **cli:** add a global --verbose flag for debugging ([#275](https://github.com/alrayyes/movie-planner/issues/275)) ([47231ea](https://github.com/alrayyes/movie-planner/commit/47231ea4d63f0850284d4c11a1b02b5b6a8c0904))

## [1.21.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.20.0...movie-planner-v1.21.0) (2026-09-07)


### Features

* **calendar:** stamp X-IMPORTER and X-IMPORTER-VERSION for debugging ([#257](https://github.com/alrayyes/movie-planner/issues/257)) ([#272](https://github.com/alrayyes/movie-planner/issues/272)) ([9250fab](https://github.com/alrayyes/movie-planner/commit/9250fabd3177e3c7423ef4fe82d33bff70f77fda))

## [1.20.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.19.0...movie-planner-v1.20.0) (2026-09-07)


### Features

* **omdb:** track and list entries with no OMDb match ([#255](https://github.com/alrayyes/movie-planner/issues/255)) ([#271](https://github.com/alrayyes/movie-planner/issues/271)) ([c642a61](https://github.com/alrayyes/movie-planner/commit/c642a61c23b46d89e036d7db64a8f9fe6d187ee4))

## [1.19.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.18.0...movie-planner-v1.19.0) (2026-09-07)


### Features

* **cli:** add update --refresh-metadata for one entry by ID ([#260](https://github.com/alrayyes/movie-planner/issues/260)) ([#268](https://github.com/alrayyes/movie-planner/issues/268)) ([b88d14d](https://github.com/alrayyes/movie-planner/commit/b88d14d544be290968294a2b6a8413ec92a139ca))

## [1.18.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.17.1...movie-planner-v1.18.0) (2026-09-07)


### Features

* **cli:** add list --limit for the N most recent entries ([#259](https://github.com/alrayyes/movie-planner/issues/259)) ([#267](https://github.com/alrayyes/movie-planner/issues/267)) ([4c55830](https://github.com/alrayyes/movie-planner/commit/4c558303550337b8a5d7231e861ef478fb50a2fa))

## [1.17.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.17.0...movie-planner-v1.17.1) (2026-09-07)


### Bug Fixes

* **sync:** stale-UID recovery no longer drops X-CITY/X-COUNTRY ([#262](https://github.com/alrayyes/movie-planner/issues/262)) ([#264](https://github.com/alrayyes/movie-planner/issues/264)) ([0313fc1](https://github.com/alrayyes/movie-planner/commit/0313fc1475ef10dee76d932e20f5a1071413c424))

## [1.17.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.16.0...movie-planner-v1.17.0) (2026-09-07)


### Features

* **import:** a real extension point for bulk-import formats ([#261](https://github.com/alrayyes/movie-planner/issues/261)) ([78b41ba](https://github.com/alrayyes/movie-planner/commit/78b41bae768d11340824ded8d8720ffa76948c9a))
* **import:** record and list import failures ([#254](https://github.com/alrayyes/movie-planner/issues/254)) ([#263](https://github.com/alrayyes/movie-planner/issues/263)) ([770e62a](https://github.com/alrayyes/movie-planner/commit/770e62a7ef797734f8c0e29160a65b29f525fd8b))


### Bug Fixes

* **deps:** bump the python-dependencies group with 5 updates ([#250](https://github.com/alrayyes/movie-planner/issues/250)) ([0b1e10e](https://github.com/alrayyes/movie-planner/commit/0b1e10e7551e64e2c37c0e508b80a088506c732a))

## [1.16.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.15.0...movie-planner-v1.16.0) (2026-09-06)


### Features

* **sync:** add sync pull - approval-gated calendar-to-store reconciliation ([#243](https://github.com/alrayyes/movie-planner/issues/243)) ([8bdd241](https://github.com/alrayyes/movie-planner/commit/8bdd24145ec6cfaafd9a27553371239e71e179f1))

## [1.15.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.14.0...movie-planner-v1.15.0) (2026-09-06)


### Features

* **trailer:** look up an entry's official trailer via TMDb ([#241](https://github.com/alrayyes/movie-planner/issues/241)) ([8700171](https://github.com/alrayyes/movie-planner/commit/8700171df1f857e3b48edc6296e9b5e903e7afcf))

## [1.14.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.13.3...movie-planner-v1.14.0) (2026-09-06)


### Features

* **omdb:** capture the rest of OMDb's response fields ([#237](https://github.com/alrayyes/movie-planner/issues/237)) ([#239](https://github.com/alrayyes/movie-planner/issues/239)) ([4b69ac2](https://github.com/alrayyes/movie-planner/commit/4b69ac2197fccf2a3ead0adc2f68a66d21cf9656))


### Documentation

* **openspec:** design capture for calendar sync pull ([#235](https://github.com/alrayyes/movie-planner/issues/235)) ([#238](https://github.com/alrayyes/movie-planner/issues/238)) ([ed67031](https://github.com/alrayyes/movie-planner/commit/ed67031d6677d612a675e8fe6b7efd598d047dce))

## [1.13.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.13.2...movie-planner-v1.13.3) (2026-09-06)


### Bug Fixes

* **venues:** alias the pre-[#227](https://github.com/alrayyes/movie-planner/issues/227) ", Amsterdam" cinema strings too ([#233](https://github.com/alrayyes/movie-planner/issues/233)) ([9a4cde0](https://github.com/alrayyes/movie-planner/commit/9a4cde0b54f8c9cf9b7d770b90a8360af51a7179))

## [1.13.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.13.1...movie-planner-v1.13.2) (2026-09-06)


### Bug Fixes

* **pathe,venues:** stop baking city into cinema, add 4 missing aliases ([#227](https://github.com/alrayyes/movie-planner/issues/227)) ([#231](https://github.com/alrayyes/movie-planner/issues/231)) ([4d76e72](https://github.com/alrayyes/movie-planner/commit/4d76e72f2fb49caeafbac59ed15cfdcd76575431))

## [1.13.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.13.0...movie-planner-v1.13.1) (2026-09-06)


### Bug Fixes

* **omdb:** strip the Dutch "(Originele versie)" suffix too ([#224](https://github.com/alrayyes/movie-planner/issues/224)) ([#225](https://github.com/alrayyes/movie-planner/issues/225)) ([f9f1123](https://github.com/alrayyes/movie-planner/commit/f9f1123167b9ac52786c55e8fd245ec02ee84d54))

## [1.13.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.12.0...movie-planner-v1.13.0) (2026-09-06)


### Features

* **pathe,calendar:** expose row/seat as X-ROW/X-SEAT ([#218](https://github.com/alrayyes/movie-planner/issues/218)) ([#228](https://github.com/alrayyes/movie-planner/issues/228)) ([352a79f](https://github.com/alrayyes/movie-planner/commit/352a79fe47daf342ca0aa449fa37c9e51d30f6e1))

## [1.12.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.11.1...movie-planner-v1.12.0) (2026-09-06)


### Features

* **calendar:** expose venue city/country as X-CITY/X-COUNTRY ([#217](https://github.com/alrayyes/movie-planner/issues/217)) ([#222](https://github.com/alrayyes/movie-planner/issues/222)) ([961644a](https://github.com/alrayyes/movie-planner/commit/961644aba0dbdc22588e579b58ede7fe7f582940))

## [1.11.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.11.0...movie-planner-v1.11.1) (2026-09-06)


### Bug Fixes

* **omdb:** strip Pathé format/edition suffixes before title search ([#216](https://github.com/alrayyes/movie-planner/issues/216)) ([#221](https://github.com/alrayyes/movie-planner/issues/221)) ([bc3a1e5](https://github.com/alrayyes/movie-planner/commit/bc3a1e56ea0c3d58e4589c08bd53da7582be0fc2))

## [1.11.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.10.1...movie-planner-v1.11.0) (2026-09-06)


### Features

* **venues:** collapse screen/format-suffixed venue aliases ([#196](https://github.com/alrayyes/movie-planner/issues/196)) ([#219](https://github.com/alrayyes/movie-planner/issues/219)) ([fcbf168](https://github.com/alrayyes/movie-planner/commit/fcbf168969038cf556ad29cca5622b43418acc1f))

## [1.10.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.10.0...movie-planner-v1.10.1) (2026-09-06)


### Bug Fixes

* **ci:** make the test job actually fail when pytest fails ([#212](https://github.com/alrayyes/movie-planner/issues/212)) ([#213](https://github.com/alrayyes/movie-planner/issues/213)) ([ab23a5b](https://github.com/alrayyes/movie-planner/commit/ab23a5b743d57d91900f1b1bbe190508b02ace07))

## [1.10.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.6...movie-planner-v1.10.0) (2026-09-06)


### Features

* **mail-import:** add a MaildirMailClient ([#211](https://github.com/alrayyes/movie-planner/issues/211)) ([ef8627b](https://github.com/alrayyes/movie-planner/commit/ef8627bd07e9950487a519a53b5cd502521cbe82))

## [1.9.6](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.5...movie-planner-v1.9.6) (2026-09-06)


### Bug Fixes

* **pathe:** parse the three remaining 2013-2019 Dutch templates ([#200](https://github.com/alrayyes/movie-planner/issues/200)) ([#209](https://github.com/alrayyes/movie-planner/issues/209)) ([ce6dc2e](https://github.com/alrayyes/movie-planner/commit/ce6dc2e90a8c1f58345e815f64d5279285049455))

## [1.9.5](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.4...movie-planner-v1.9.5) (2026-09-06)


### Bug Fixes

* **cli,mail-import:** richer --help text, and a man-page generation bug ([#205](https://github.com/alrayyes/movie-planner/issues/205)) ([2173fae](https://github.com/alrayyes/movie-planner/commit/2173faec152658eac44c6689125219dec31291f1))

## [1.9.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.3...movie-planner-v1.9.4) (2026-09-06)


### Bug Fixes

* **mail-import:** a URL's own digits no longer defeat placeholder detection ([#202](https://github.com/alrayyes/movie-planner/issues/202)) ([9ed2522](https://github.com/alrayyes/movie-planner/commit/9ed25225fd55f4276334c656519b73a5a75c4f4c))

## [1.9.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.2...movie-planner-v1.9.3) (2026-09-06)


### Documentation

* **contributing:** require OMDb-minimization as an explicit AC ([#198](https://github.com/alrayyes/movie-planner/issues/198)) ([3a674cf](https://github.com/alrayyes/movie-planner/commit/3a674cf60359b94b50a9439545d1f9e0145911c0))

## [1.9.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.1...movie-planner-v1.9.2) (2026-09-06)


### Documentation

* **architecture:** refresh diagram and note current known gaps ([#197](https://github.com/alrayyes/movie-planner/issues/197)) ([075eb66](https://github.com/alrayyes/movie-planner/commit/075eb667c707c2da41df894aace738fb7c235309))

## [1.9.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.9.0...movie-planner-v1.9.1) (2026-09-06)


### Bug Fixes

* **pathe:** never treat an attachment-disposed part as the body ([#194](https://github.com/alrayyes/movie-planner/issues/194)) ([fcb9002](https://github.com/alrayyes/movie-planner/commit/fcb9002d57506a13b9e9d779a655406a4f997c5e)), closes [#193](https://github.com/alrayyes/movie-planner/issues/193)

## [1.9.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.8.1...movie-planner-v1.9.0) (2026-09-06)


### Features

* **mail-import:** scan an additional mbox folder alongside INBOX ([#189](https://github.com/alrayyes/movie-planner/issues/189)) ([e699766](https://github.com/alrayyes/movie-planner/commit/e6997667aa783a40d92e98f02155f9e52f9cdc2e)), closes [#188](https://github.com/alrayyes/movie-planner/issues/188)


### Bug Fixes

* **mail-import:** never treat an attachment-disposed part as the body ([#192](https://github.com/alrayyes/movie-planner/issues/192)) ([5334495](https://github.com/alrayyes/movie-planner/commit/5334495d2482764971f243644b7703b0fb83bf1c)), closes [#191](https://github.com/alrayyes/movie-planner/issues/191)

## [1.8.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.8.0...movie-planner-v1.8.1) (2026-09-06)


### Bug Fixes

* **store:** backfill venue coordinates independently of chain/city/country ([#186](https://github.com/alrayyes/movie-planner/issues/186)) ([d740f98](https://github.com/alrayyes/movie-planner/commit/d740f98e1aee5239610d9790340f9529372cb8f2)), closes [#185](https://github.com/alrayyes/movie-planner/issues/185)

## [1.8.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.7.0...movie-planner-v1.8.0) (2026-09-06)


### Features

* **calendar:** surface venue GPS coordinates as VEVENT GEO ([#183](https://github.com/alrayyes/movie-planner/issues/183)) ([7c1efdc](https://github.com/alrayyes/movie-planner/commit/7c1efdcc35df21d593b260f8c8d9ccb71a3ef9e7)), closes [#170](https://github.com/alrayyes/movie-planner/issues/170)

## [1.7.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.6.0...movie-planner-v1.7.0) (2026-09-06)


### Features

* **cli:** prompt interactively for CalDAV/OMDb settings on init ([#180](https://github.com/alrayyes/movie-planner/issues/180)) ([d31553b](https://github.com/alrayyes/movie-planner/commit/d31553b28bb34467dc12ea48f1d795e50be0faa8))

## [1.6.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.5.5...movie-planner-v1.6.0) (2026-09-06)


### Features

* **config:** let movie-planner and pathe-mail-import share one file ([#176](https://github.com/alrayyes/movie-planner/issues/176)) ([7d1e07d](https://github.com/alrayyes/movie-planner/commit/7d1e07db6d9af9fe3367982bce4d7fb500269c23))

## [1.5.5](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.5.4...movie-planner-v1.5.5) (2026-09-06)


### Bug Fixes

* **pathe:** from-pathe-email handles a real HTML-only confirmation ([#178](https://github.com/alrayyes/movie-planner/issues/178)) ([b1c4803](https://github.com/alrayyes/movie-planner/commit/b1c4803845aa48be59f68df9b3e34761298ceba9)), closes [#162](https://github.com/alrayyes/movie-planner/issues/162)

## [1.5.4](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.5.3...movie-planner-v1.5.4) (2026-09-06)


### Bug Fixes

* **mail-import:** parse a third real Pathé template ([#174](https://github.com/alrayyes/movie-planner/issues/174)) ([7a19b22](https://github.com/alrayyes/movie-planner/commit/7a19b225b98b007b58c81051b68250e668057346)), closes [#171](https://github.com/alrayyes/movie-planner/issues/171)

## [1.5.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.5.2...movie-planner-v1.5.3) (2026-09-06)


### Bug Fixes

* **sync:** recover when an entry's caldav_uid is stale ([#172](https://github.com/alrayyes/movie-planner/issues/172)) ([3ecbe01](https://github.com/alrayyes/movie-planner/commit/3ecbe0149ca20fcfb9c7013cbcc1893bef41b23d)), closes [#166](https://github.com/alrayyes/movie-planner/issues/166)

## [1.5.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.5.1...movie-planner-v1.5.2) (2026-09-05)


### Bug Fixes

* **mail-import:** parse real, HTML-only Pathé confirmations ([#163](https://github.com/alrayyes/movie-planner/issues/163)) ([6d7b45f](https://github.com/alrayyes/movie-planner/commit/6d7b45f895e86956458a399107bd40797b57d12d))

## [1.5.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.5.0...movie-planner-v1.5.1) (2026-09-05)


### Bug Fixes

* **mail-import:** wire --since/--until into fetch ([#161](https://github.com/alrayyes/movie-planner/issues/161)) ([07bbd55](https://github.com/alrayyes/movie-planner/commit/07bbd551a68d9ecfe1b3fc59dfa287135b3d519c))

## [1.5.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.4.0...movie-planner-v1.5.0) (2026-09-05)


### Features

* **docker:** buildable pathe-mail-import image, usage docs, man pages ([#155](https://github.com/alrayyes/movie-planner/issues/155)) ([ba3fcdf](https://github.com/alrayyes/movie-planner/commit/ba3fcdf14ef5ec479a496ea0a16e6fd04396726f))

## [1.4.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.3.0...movie-planner-v1.4.0) (2026-09-05)


### Features

* **mail-import:** piped composition mode, import stdin support ([#153](https://github.com/alrayyes/movie-planner/issues/153)) ([d6a7390](https://github.com/alrayyes/movie-planner/commit/d6a739018239b3bef128618ec849a5975de3ffcd)), closes [#140](https://github.com/alrayyes/movie-planner/issues/140)

## [1.3.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.2.0...movie-planner-v1.3.0) (2026-09-05)


### Features

* **mail-import:** chain dispatch, Pathé translation script, fetch ([#151](https://github.com/alrayyes/movie-planner/issues/151)) ([3cb2c32](https://github.com/alrayyes/movie-planner/commit/3cb2c32672d25c42df1764eb3891a2d17c1818f1))

## [1.2.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.1.0...movie-planner-v1.2.0) (2026-09-05)


### Features

* **mail-import:** scaffold pathe-mail-import, IMAP/mbox adapters ([#149](https://github.com/alrayyes/movie-planner/issues/149)) ([b642e30](https://github.com/alrayyes/movie-planner/commit/b642e309242f5ad5c3e0ef2f91832cadb1ab7ec3))

## [1.1.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v1.0.0...movie-planner-v1.1.0) (2026-09-05)


### Features

* **duplicates:** flag overlapping screening times ([#147](https://github.com/alrayyes/movie-planner/issues/147)) ([fe14b22](https://github.com/alrayyes/movie-planner/commit/fe14b22041fb246d2257ce0b790a6baa8e38b1ea)), closes [#142](https://github.com/alrayyes/movie-planner/issues/142)

## [1.0.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.21.3...movie-planner-v1.0.0) (2026-09-05)


### ⚠ BREAKING CHANGES

* **import:** a CSV/JSON row supplying booking_ref no longer has it stored. from-pathe-email is unaffected - it never went through this code path.

### Features

* **import:** drop booking_ref, add an opaque source field ([#143](https://github.com/alrayyes/movie-planner/issues/143)) ([27f3cde](https://github.com/alrayyes/movie-planner/commit/27f3cdea8b4018375bae0310677fbc20475fe49c))

## [0.21.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.21.2...movie-planner-v0.21.3) (2026-09-05)


### Documentation

* **import:** add a JSON Schema for the import row shape ([#136](https://github.com/alrayyes/movie-planner/issues/136)) ([8cff65d](https://github.com/alrayyes/movie-planner/commit/8cff65d3ce62bf72767b629828025c4a2285b598))

## [0.21.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.21.1...movie-planner-v0.21.2) (2026-09-05)


### Documentation

* link movie-planner-web and add a --help screenshot ([#135](https://github.com/alrayyes/movie-planner/issues/135)) ([99000dd](https://github.com/alrayyes/movie-planner/commit/99000dd3735513d17caa542089e2d3e6c2b2843f))

## [0.21.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.21.0...movie-planner-v0.21.1) (2026-09-05)


### Bug Fixes

* **omdb:** restrict title lookups to movies ([#133](https://github.com/alrayyes/movie-planner/issues/133)) ([e360197](https://github.com/alrayyes/movie-planner/commit/e3601973601ca553088e762019a808fee5ba4c07)), closes [#132](https://github.com/alrayyes/movie-planner/issues/132)

## [0.21.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.20.0...movie-planner-v0.21.0) (2026-09-05)


### Features

* **import:** accept OMDb-derived fields directly on a row ([#130](https://github.com/alrayyes/movie-planner/issues/130)) ([06b865f](https://github.com/alrayyes/movie-planner/commit/06b865f88cc2675ed268af9a535ffe6434f92196))

## [0.20.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.19.1...movie-planner-v0.20.0) (2026-09-05)


### Features

* fetch director, actors, genre, and release year from OMDb ([#127](https://github.com/alrayyes/movie-planner/issues/127)) ([47240fa](https://github.com/alrayyes/movie-planner/commit/47240fac6a614f2f0de67dbab335808e6dd51b74))

## [0.19.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.19.0...movie-planner-v0.19.1) (2026-09-05)


### Bug Fixes

* sync refresh checks every OMDb field, not just imdb_rating ([#125](https://github.com/alrayyes/movie-planner/issues/125)) ([589374e](https://github.com/alrayyes/movie-planner/commit/589374e02343eb458e647dc19dcbbfe45e317809)), closes [#124](https://github.com/alrayyes/movie-planner/issues/124)

## [0.19.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.18.0...movie-planner-v0.19.0) (2026-09-05)


### Features

* **omdb:** try a year-scoped title search before falling back ([#122](https://github.com/alrayyes/movie-planner/issues/122)) ([3e281b7](https://github.com/alrayyes/movie-planner/commit/3e281b7b501bf369796e8cc44c24aa4da218faeb)), closes [#87](https://github.com/alrayyes/movie-planner/issues/87)

## [0.18.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.17.1...movie-planner-v0.18.0) (2026-09-05)


### Features

* switch CalDAV UID generation from uuid4 to uuid7 ([#120](https://github.com/alrayyes/movie-planner/issues/120)) ([02ab70a](https://github.com/alrayyes/movie-planner/commit/02ab70a830c913c85cbf8f453486e5effc514a66)), closes [#118](https://github.com/alrayyes/movie-planner/issues/118)

## [0.17.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.17.0...movie-planner-v0.17.1) (2026-09-05)


### Bug Fixes

* persist and push poster_url, detect Ghostty for inline posters ([#117](https://github.com/alrayyes/movie-planner/issues/117)) ([bf5adf3](https://github.com/alrayyes/movie-planner/commit/bf5adf3ef6d4a4146f2a00679ccfc2f075fc1392)), closes [#114](https://github.com/alrayyes/movie-planner/issues/114)

## [0.17.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.16.0...movie-planner-v0.17.0) (2026-09-05)


### Features

* add a chain/location structure for venues ([#113](https://github.com/alrayyes/movie-planner/issues/113)) ([5a941b5](https://github.com/alrayyes/movie-planner/commit/5a941b524f78bf54fd233834b1a5706b7efbdb25)), closes [#111](https://github.com/alrayyes/movie-planner/issues/111)

## [0.16.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.15.0...movie-planner-v0.16.0) (2026-09-05)


### Features

* add a free-text notes field to logged entries ([#110](https://github.com/alrayyes/movie-planner/issues/110)) ([565b214](https://github.com/alrayyes/movie-planner/commit/565b21459c4ea8387539125d94c8760a54d5d55c))

## [0.15.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.14.0...movie-planner-v0.15.0) (2026-09-05)


### Features

* **cli:** add show command with structured output and inline posters ([#107](https://github.com/alrayyes/movie-planner/issues/107)) ([fbe50f9](https://github.com/alrayyes/movie-planner/commit/fbe50f9e38432f1ba6df66e7ae6fcf9af18bfccb)), closes [#106](https://github.com/alrayyes/movie-planner/issues/106)

## [0.14.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.13.1...movie-planner-v0.14.0) (2026-09-05)


### Features

* **cli:** add --force to sync refresh to re-fetch existing ratings ([#104](https://github.com/alrayyes/movie-planner/issues/104)) ([aeadc48](https://github.com/alrayyes/movie-planner/commit/aeadc484ef9b54bc4b1a2497a16e75756215df59)), closes [#103](https://github.com/alrayyes/movie-planner/issues/103)

## [0.13.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.13.0...movie-planner-v0.13.1) (2026-09-05)


### Documentation

* publish the CalDAV data contract for movie-planner-web ([#101](https://github.com/alrayyes/movie-planner/issues/101)) ([5169c9c](https://github.com/alrayyes/movie-planner/commit/5169c9c61ee405083bf614e4c2efd3220882b817)), closes [#100](https://github.com/alrayyes/movie-planner/issues/100)

## [0.13.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.12.0...movie-planner-v0.13.0) (2026-09-05)


### Features

* **cli:** add --no-metadata to import for rate-limited bulk imports ([#96](https://github.com/alrayyes/movie-planner/issues/96)) ([0a88998](https://github.com/alrayyes/movie-planner/commit/0a889985c657ba85b78b2f1f59d687b84d73258d)), closes [#95](https://github.com/alrayyes/movie-planner/issues/95)

## [0.12.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.11.0...movie-planner-v0.12.0) (2026-09-05)


### Features

* **omdb:** auto-populate imdb_url and include it in calendar descriptions ([#93](https://github.com/alrayyes/movie-planner/issues/93)) ([59b8666](https://github.com/alrayyes/movie-planner/commit/59b8666e8a947988e4d4d7be4a69b89c13ec1aad)), closes [#92](https://github.com/alrayyes/movie-planner/issues/92)

## [0.11.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.10.2...movie-planner-v0.11.0) (2026-09-05)


### Features

* **cli:** scope sync refresh to a date range or single date ([#90](https://github.com/alrayyes/movie-planner/issues/90)) ([4284819](https://github.com/alrayyes/movie-planner/commit/4284819ec25bd173da8b58b3e6db86131850d7be)), closes [#89](https://github.com/alrayyes/movie-planner/issues/89)

## [0.10.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.10.1...movie-planner-v0.10.2) (2026-09-03)


### Documentation

* fix stale openspec change paths after archiving add-os-packaging ([#75](https://github.com/alrayyes/movie-planner/issues/75)) ([404bc6d](https://github.com/alrayyes/movie-planner/commit/404bc6dd587ced8e9a0605894c11aec02c39afc9))

## [0.10.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.10.0...movie-planner-v0.10.1) (2026-09-03)


### Documentation

* **openspec:** archive add-pathe-email-import, sync its specs ([#73](https://github.com/alrayyes/movie-planner/issues/73)) ([0fed883](https://github.com/alrayyes/movie-planner/commit/0fed883eb74073f6817150063e9befdaf674ef0b))

## [0.10.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.9.3...movie-planner-v0.10.0) (2026-09-03)


### Features

* parse Pathé booking emails, and give calendar events real content ([#70](https://github.com/alrayyes/movie-planner/issues/70)) ([4660387](https://github.com/alrayyes/movie-planner/commit/4660387b0f33486c1632f5b4d6e49b3da97589c2))

## [0.9.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.9.2...movie-planner-v0.9.3) (2026-09-01)


### Documentation

* **openspec:** archive add-os-packaging, sync the packaging spec ([#64](https://github.com/alrayyes/movie-planner/issues/64)) ([a186283](https://github.com/alrayyes/movie-planner/commit/a18628388fb31d24f135ef8acdbb274e5608aaff))

## [0.9.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.9.1...movie-planner-v0.9.2) (2026-09-01)


### Documentation

* add Nix/NixOS to docs/INSTALL.md, close out the Nix flake tasks ([#62](https://github.com/alrayyes/movie-planner/issues/62)) ([eaffb64](https://github.com/alrayyes/movie-planner/commit/eaffb6449d855158df9f7574d92a00945882a727))

## [0.9.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.9.0...movie-planner-v0.9.1) (2026-09-01)


### Bug Fixes

* **nix:** revert the broad mapAttrs doCheck override, add aiohttp ([#60](https://github.com/alrayyes/movie-planner/issues/60)) ([393991d](https://github.com/alrayyes/movie-planner/commit/393991d5272ac5473847605d393300a655487ebf))

## [0.9.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.8.3...movie-planner-v0.9.0) (2026-09-01)


### Features

* **config:** flag/env overrides, password_command, and audit follow-up ([#58](https://github.com/alrayyes/movie-planner/issues/58)) ([f58a32b](https://github.com/alrayyes/movie-planner/commit/f58a32bcbb98ef562169b280d2b3613721738eb0))

## [0.8.3](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.8.2...movie-planner-v0.8.3) (2026-09-01)


### Bug Fixes

* **nix:** commit flake.lock and cache the nix store between CI runs ([#56](https://github.com/alrayyes/movie-planner/issues/56)) ([aa7b411](https://github.com/alrayyes/movie-planner/commit/aa7b41184b00991ae4777e22aa97e47c11aaff0e))

## [0.8.2](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.8.1...movie-planner-v0.8.2) (2026-09-01)


### Bug Fixes

* **nix:** relax the exact-pin runtime deps check for icalendar/typer ([#54](https://github.com/alrayyes/movie-planner/issues/54)) ([d8968de](https://github.com/alrayyes/movie-planner/commit/d8968de7d749835ef3d556611b3c92e5663f8a67))

## [0.8.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.8.0...movie-planner-v0.8.1) (2026-09-01)


### Bug Fixes

* **nix:** disable checks on a flaky nixpkgs transitive test dependency ([#51](https://github.com/alrayyes/movie-planner/issues/51)) ([978b59f](https://github.com/alrayyes/movie-planner/commit/978b59f04119c221599d075a437fffd38f96c66c))
* **nix:** fill in the real uv-build source hash ([#49](https://github.com/alrayyes/movie-planner/issues/49)) ([fdb30c1](https://github.com/alrayyes/movie-planner/commit/fdb30c13fc5ff5128f7bceeceb6a021785eaef05))
* **release:** use a real-identity token for release-please and auto-merge ([#52](https://github.com/alrayyes/movie-planner/issues/52)) ([5e1066f](https://github.com/alrayyes/movie-planner/commit/5e1066f6cb1a164381e66e7fec0600137b50ccbf))

## [0.8.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.7.0...movie-planner-v0.8.0) (2026-08-31)


### Features

* add a Nix flake ([#44](https://github.com/alrayyes/movie-planner/issues/44)) ([6608b2b](https://github.com/alrayyes/movie-planner/commit/6608b2b3aec98151b2380db1375f3a1a07fc143d))


### Bug Fixes

* **nix:** override uv-build to the version this project needs ([#48](https://github.com/alrayyes/movie-planner/issues/48)) ([9e1b763](https://github.com/alrayyes/movie-planner/commit/9e1b76397a711776da798de08cec1d33e8621c48))


### Documentation

* add docs/INSTALL.md ([#46](https://github.com/alrayyes/movie-planner/issues/46)) ([9acf5fd](https://github.com/alrayyes/movie-planner/commit/9acf5fd542998164b907fb56224170030c37758d))

## [0.7.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.6.0...movie-planner-v0.7.0) (2026-08-31)


### Features

* add an AUR PKGBUILD ([#45](https://github.com/alrayyes/movie-planner/issues/45)) ([1a548ad](https://github.com/alrayyes/movie-planner/commit/1a548ad4a7dbf200317026f012db1abf1a90fb2d))


### Bug Fixes

* **ci:** strip release-please's real tag prefix for nfpm ([#43](https://github.com/alrayyes/movie-planner/issues/43)) ([76751a7](https://github.com/alrayyes/movie-planner/commit/76751a7370be6523b2e7f4ce1a6cd298b320d80b))
* **release:** add workflow_dispatch as a manual recovery trigger ([#41](https://github.com/alrayyes/movie-planner/issues/41)) ([363ad65](https://github.com/alrayyes/movie-planner/commit/363ad65562445e4550d079ad6008d281d927d06b))

## [0.6.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.5.1...movie-planner-v0.6.0) (2026-08-31)


### Features

* add .deb/.rpm packaging via nfpm ([#39](https://github.com/alrayyes/movie-planner/issues/39)) ([7e3b0a4](https://github.com/alrayyes/movie-planner/commit/7e3b0a498937ad6c3b2988b7d32d7f6864a04543))

## [0.5.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.5.0...movie-planner-v0.5.1) (2026-08-31)


### Bug Fixes

* bring repo in line with a few standing conventions ([#33](https://github.com/alrayyes/movie-planner/issues/33)) ([7fc5a05](https://github.com/alrayyes/movie-planner/commit/7fc5a05eb524ca388cb350c3bd63f45dd7be7039))

## [0.5.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.4.1...movie-planner-v0.5.0) (2026-08-30)


### Features

* **cli:** add an init command to write a starter config.toml ([#29](https://github.com/alrayyes/movie-planner/issues/29)) ([f6c553a](https://github.com/alrayyes/movie-planner/commit/f6c553a553b993416b84aae3b65857eea5744115)), closes [#28](https://github.com/alrayyes/movie-planner/issues/28)

## [0.4.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.4.0...movie-planner-v0.4.1) (2026-08-30)


### Documentation

* **changelog:** deduplicate entries caused by merge-commit PRs ([#26](https://github.com/alrayyes/movie-planner/issues/26)) ([6d75144](https://github.com/alrayyes/movie-planner/commit/6d75144e0ec8e9e7241f78b14beb526e4a960df1))

## [0.4.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.3.1...movie-planner-v0.4.0) (2026-08-30)


### Features

* **docker:** publish a Docker image alongside each release ([f98914c](https://github.com/alrayyes/movie-planner/commit/f98914cf3e66995bd9629d80664fdcf267762dc6))

## [0.3.1](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.3.0...movie-planner-v0.3.1) (2026-08-30)


### Documentation

* add pip/pipx install instructions to the README ([89b3088](https://github.com/alrayyes/movie-planner/commit/89b3088496cc3caa29346bbcd9168bf8acf3be37))

## [0.3.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.2.0...movie-planner-v0.3.0) (2026-08-30)


### Features

* **cli:** wire log, list, update, delete, locations, import, and sync retry commands ([d5f299c](https://github.com/alrayyes/movie-planner/commit/d5f299c9a5f1fb0b40a2fb05f2c53d32d9942654))

## [0.2.0](https://github.com/alrayyes/movie-planner/compare/movie-planner-v0.1.0...movie-planner-v0.2.0) (2026-08-30)


### Features

* **calendar-sync:** push-only sync to a Baikal calendar ([665b5b7](https://github.com/alrayyes/movie-planner/commit/665b5b7731fdfcf3f237c668715b8dcee1479fa5))
* **ci:** upload coverage to Codecov ([#13](https://github.com/alrayyes/movie-planner/issues/13)) ([7aacb61](https://github.com/alrayyes/movie-planner/commit/7aacb61ad8c42a5937065e26d1e48e4600dc59f9))
* **config:** load CalDAV, OMDb, and storage settings from TOML ([b441985](https://github.com/alrayyes/movie-planner/commit/b44198561399a9e98aa17c7949459fe09d370dc9))
* **duplicates:** fuzzy title matching gated to the same day ([963a371](https://github.com/alrayyes/movie-planner/commit/963a371e541c00480c933918f9080565749e4b6b))
* **import:** bulk import from CSV, JSON, and org-mode ([fe9c97c](https://github.com/alrayyes/movie-planner/commit/fe9c97c5c6b272588f93061192a2a25637bc57ba))
* **metadata:** add OMDb ratings and manual Letterboxd link/rating ([286caf2](https://github.com/alrayyes/movie-planner/commit/286caf2c19ac05574ae0322c26324c968151b080))
* **store:** local SQLite store for entries, media, and venues ([e95555c](https://github.com/alrayyes/movie-planner/commit/e95555ce48be3db057aacb531ae83249f16cb0f2))


### Bug Fixes

* **duplicates:** add caldav_uid to the test Entry helper ([8126873](https://github.com/alrayyes/movie-planner/commit/81268738a438958cc0bcb454cfc3779e9ecc525c))
* **import:** drop org-mode support, use fictional test/example data ([1d26643](https://github.com/alrayyes/movie-planner/commit/1d26643f4cb7fdfc2063daf699f070bf0ee7da69))
* replace real viewing history with fictional data in tests/specs ([d1f540a](https://github.com/alrayyes/movie-planner/commit/d1f540a9ac2d7a6b555ec5ec7fd39daf55c7efc4))
* **store:** close SQLite connections opened by tests ([137a864](https://github.com/alrayyes/movie-planner/commit/137a8648ef7a4dded33dd622af8cbdf1b183a67b))
* use scaffold's original bun lockfile and exclude openspec/ from prose lint ([c7cf144](https://github.com/alrayyes/movie-planner/commit/c7cf14427b7bda920dbb6bd0f6e086b364c7b111))
