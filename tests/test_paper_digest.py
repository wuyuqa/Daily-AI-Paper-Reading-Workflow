"""Unit tests for the lightweight daily paper digest pipeline."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from src.paper_digest import (
    build_seen_index,
    classify_tier,
    is_seen,
    load_config,
    merge_and_dedupe,
    resolve_today,
    run_cleanup,
    run_record,
    run_verify,
    score_candidate,
)
from src.sources import (
    PaperCandidate,
    extract_code_url,
    make_canonical_id,
    match_top_venue,
    normalize_arxiv_id,
    normalize_doi,
    reconstruct_openalex_abstract,
)


def test_normalizers_and_canonical_id() -> None:
    assert normalize_doi("https://doi.org/10.1145/3576915.3623123") == "10.1145/3576915.3623123"
    assert normalize_arxiv_id("https://arxiv.org/abs/2601.12345v2") == "2601.12345"
    assert make_canonical_id("Foo", arxiv_id="2601.12345v1") == "arxiv:2601.12345"
    assert make_canonical_id("Foo", doi="https://doi.org/10.1109/SP.2026.1") == "doi:10.1109/sp.2026.1"


def test_top_venue_word_boundary_matching() -> None:
    venues = ["CCS", "S&P", "NDSS", "ICRA", "USENIX Security", "IEEE Robotics and Automation Letters"]
    assert match_top_venue("ACM CCS 2026", venues)
    assert match_top_venue("2026 IEEE Symposium on S&P", venues)
    assert match_top_venue("Proceedings of ICRA 2026", venues)
    assert match_top_venue("35th USENIX Security Symposium", venues)
    # Must exclude workshops / companion tracks from main top-venue bucket
    assert not match_top_venue("2026 IEEE Symposium on S&P Workshops", venues)
    assert not match_top_venue("ICSE Companion Proceedings", venues)
    # Must not false-match short acronym inside unrelated words
    assert not match_top_venue("Success Stories in Robotics", venues)
    assert not match_top_venue("ArXiv Preprint", venues)


def test_reconstruct_openalex_abstract_and_code_url() -> None:
    inv = {"Fuzzing": [0], "ROS2": [1], "DDS": [2], "at": [3], "https://github.com/org/ros2fuzz.": [4]}
    text = reconstruct_openalex_abstract(inv)
    assert text == "Fuzzing ROS2 DDS at https://github.com/org/ros2fuzz."
    assert extract_code_url(text) == "https://github.com/org/ros2fuzz"


def test_dedupe_merge_and_scoring() -> None:
    seen_state = {
        "version": 1,
        "papers": [
            {
                "id": "arxiv:2505.00001",
                "title": "Already Read ROS2 Paper",
                "arxiv_id": "2505.00001",
            }
        ],
    }
    seen_idx = build_seen_index(seen_state)

    p_seen = PaperCandidate(
        id="arxiv:2505.00001",
        title="Already Read ROS2 Paper",
        arxiv_id="2505.00001",
    )
    assert is_seen(p_seen, seen_idx)

    p_dblp = PaperCandidate(
        id="dblp:ros2logicfuzz",
        title="ROS2LogicFuzz: Finding Logic Vulnerabilities in DDS",
        venue="ACM CCS",
        is_top_venue=True,
        published_date="2026-08-01",
    )
    p_oa = PaperCandidate(
        id="oa:ros2logicfuzz",
        title="ROS2LogicFuzz: Finding Logic Vulnerabilities in DDS!",
        venue="arXiv",
        abstract="Stateful fuzzing for ROS2 and Fast DDS finding 12 logic bugs.",
        pdf_url="https://arxiv.org/pdf/2608.00123.pdf",
        code_url="https://github.com/demo/ros2logicfuzz",
        citations=8,
        published_date="2026-08-15",
    )
    p_survey = PaperCandidate(
        id="arxiv:2609.00999",
        title="A Survey on Robot Security",
        abstract="A systematic review of robot security papers.",
        published_date="2026-09-01",
    )

    scoring_cfg = {
        "tier1_target_terms": ["ros2", "dds", "robot", "robotic"],
        "high_priority_terms": ["ros2", "dds", "logic vulnerability", "logic bug", "stateful fuzzing"],
        "medium_priority_terms": ["fuzzing", "robot", "security"],
        "negative_terms": ["survey", "systematic review", "sandbox", "enclave"],
    }

    p_defense = PaperCandidate(
        id="doi:10.1145/sandbox",
        title="ESROS2: Application Sandboxes for Secure ROS2",
        abstract="Application sandbox and enclave isolation for ROS2.",
        published_date="2026-11-14",
    )

    merged = merge_and_dedupe(
        [p_seen, p_dblp, p_oa, p_survey, p_defense],
        seen_index=seen_idx,
        scoring_cfg=scoring_cfg,
        limit=10,
        today=date(2026, 12, 10),
    )
    assert len(merged) == 1
    assert merged[0].tier == "tier1"
    assert merged[0].is_top_venue is True
    assert merged[0].code_url == "https://github.com/demo/ros2logicfuzz"
    assert merged[0].citations == 8
    assert score_candidate(p_survey, scoring_cfg, today=date(2026, 12, 10)) < 0
    assert classify_tier(PaperCandidate(id="t2", title="Stateful Protocol Fuzzing for IoT"), scoring_cfg) == "tier2"


def test_run_record_persists_and_deduplicates(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("src.paper_digest.PROJECT_ROOT", tmp_path)
    meta_path = tmp_path / "selected.json"
    meta_path.write_text(
        json.dumps(
            [
                {
                    "id": "arxiv:2611.11111",
                    "title": "Finding Stateful Logic Bugs in ROS 2 DDS Middleware",
                    "arxiv_id": "2611.11111",
                    "venue": "NDSS 2026",
                    "role": "core_top_venue",
                },
                {
                    "id": "arxiv:2611.11111",
                    "title": "Finding Stateful Logic Bugs in ROS 2 DDS Middleware",
                    "arxiv_id": "2611.11111",
                    "venue": "NDSS 2026",
                    "role": "core_top_venue",
                },
            ]
        ),
        encoding="utf-8",
    )
    cfg = {"paths": {"state_file": "state/seen_papers.json"}}
    res = run_record(cfg, meta_path, "digests/2026-12-10.md")
    assert res["added"] == 1
    assert res["total_seen"] == 1

    # Second run should add 0 duplicates
    res2 = run_record(cfg, meta_path, "digests/2026-12-10.md")
    assert res2["added"] == 0
    assert res2["total_seen"] == 1


def test_fuzzy_title_dedup_and_verify_gate(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("src.paper_digest.PROJECT_ROOT", tmp_path)
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "seen_papers.json").write_text(
        json.dumps(
            {
                "version": 1,
                "papers": [
                    {
                        "id": "doi:10.14722/ndss.2026.231014",
                        "title": "ADGFUZZ: Assignment Dependency-Guided Fuzzing for Robotic Vehicles",
                        "doi": "10.14722/ndss.2026.231014",
                        "arxiv_id": "",
                    },
                    {
                        "id": "arxiv:2612.02290",
                        "title": "GigaEvo-Robotics: From Failed Rollouts to Reusable Skills for Long-Horizon Tasks in Simulation and on Real Robots",
                        "arxiv_id": "2612.02290",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    cfg = {"paths": {"state_file": "state/seen_papers.json"}}

    # 1) Camera-ready / arXiv variant with slightly different title & different ID must be caught
    dup_meta = tmp_path / "dup.json"
    dup_meta.write_text(
        json.dumps(
            [
                {
                    "id": "arxiv:2601.99999",
                    "title": "ADGFuzz: Assignment Dependency Guided Fuzzing for Robotic Vehicle",
                },
                {
                    "id": "hf:gigaevo",
                    "title": "GigaEvo-Robotics: From Failed Rollouts to Reusable Skills for Long-Horizon Tasks",
                },
            ]
        ),
        encoding="utf-8",
    )
    res_dup = run_verify(cfg, dup_meta)
    assert res_dup["ok"] is False
    assert len(res_dup["duplicates_in_history"]) == 2

    # 2) Clean unseen papers pass; duplicate inside same batch fails
    clean_meta = tmp_path / "clean.json"
    clean_meta.write_text(
        json.dumps(
            [
                {"id": "arxiv:2608.06088", "title": "IcFuzz: Fuzzing Isaac Sim with Semantic Stage Guidance"},
                {"id": "doi:10.1109/icra.2026.1", "title": "The Case of Metadata Leakage in ROS 2"},
            ]
        ),
        encoding="utf-8",
    )
    assert run_verify(cfg, clean_meta)["ok"] is True

    batch_dup_meta = tmp_path / "batch_dup.json"
    batch_dup_meta.write_text(
        json.dumps(
            [
                {"id": "arxiv:2608.06088", "title": "IcFuzz: Fuzzing Isaac Sim with Semantic Stage Guidance"},
                {"id": "oa:icfuzz", "title": "IcFuzz: Fuzzing Isaac Sim with Semantic Stage Guidance!"},
            ]
        ),
        encoding="utf-8",
    )
    res_batch = run_verify(cfg, batch_dup_meta)
    assert res_batch["ok"] is False
    assert len(res_batch["duplicates_within_batch"]) == 1


def test_url_dedup_and_auto_pdf_cleanup(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("src.paper_digest.PROJECT_ROOT", tmp_path)
    fulltext_dir = tmp_path / "cache" / "fulltext"
    fulltext_dir.mkdir(parents=True, exist_ok=True)
    fake_pdf = fulltext_dir / "paper1.pdf"
    fake_txt = fulltext_dir / "paper1.txt"
    fake_pdf.write_bytes(b"%PDF-1.4 dummy")
    fake_txt.write_text("dummy text", encoding="utf-8")

    meta_path = tmp_path / "news.json"
    meta_path.write_text(
        json.dumps(
            [
                {
                    "id": "news:unitree-demo",
                    "title": "Unitree Launches New Humanoid SDK",
                    "url": "https://example.com/news/unitree-sdk/",
                    "role": "frontier_embodied",
                }
            ]
        ),
        encoding="utf-8",
    )
    cfg = {"paths": {"state_file": "state/seen_papers.json", "cache_dir": "cache"}}
    res = run_record(cfg, meta_path, "digests/2026-12-10.md", auto_cleanup=True)
    assert res["added"] == 1
    assert res["cleanup"]["removed_files"] == 2
    assert not fake_pdf.exists()
    assert not fake_txt.exists()

    # Same news URL with different title must be caught by verify
    repost_path = tmp_path / "repost.json"
    repost_path.write_text(
        json.dumps(
            [
                {
                    "id": "hn:99999",
                    "title": "Totally Different Headline About Same Link",
                    "url": "http://www.example.com/news/unitree-sdk",
                }
            ]
        ),
        encoding="utf-8",
    )
    v = run_verify(cfg, repost_path)
    assert v["ok"] is False
    assert len(v["duplicates_in_history"]) == 1

    # Explicit cleanup on empty dir is safe
    assert run_cleanup(cfg)["removed_files"] == 0


def test_load_config_precedence_and_upload_fallback(tmp_path: Path, monkeypatch) -> None:
    base_cfg = tmp_path / "config.yaml"
    base_cfg.write_text("profile:\n  timezone: Asia/Shanghai\n", encoding="utf-8")

    upload_cfg = tmp_path / "upload_config.local.yaml"
    upload_cfg.write_text(
        'email:\n  recipient: "upload@outlook.com"\n  subject_prefix: "[上传]"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr("src.paper_digest.DEFAULT_UPLOAD_LOCAL_CONFIG", upload_cfg)
    for var in (
        "DIGEST_LOCAL_CONFIG",
        "DIGEST_RECIPIENT",
        "DIGEST_SUBJECT_PREFIX",
        "DIGEST_GMAIL_ACCOUNT",
        "OPENALEX_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    # 1) Falls back to uploaded project resource when repo config.local.yaml is absent
    cfg1 = load_config(base_cfg)
    assert cfg1["local"]["email"]["recipient"] == "upload@outlook.com"
    assert cfg1["local"]["email"]["subject_prefix"] == "[上传]"

    # 2) Repo config.local.yaml overrides upload fallback
    local_cfg = tmp_path / "config.local.yaml"
    local_cfg.write_text(
        'email:\n  recipient: "local@outlook.com"\n  subject_prefix: "[本地]"\n',
        encoding="utf-8",
    )
    cfg2 = load_config(base_cfg)
    assert cfg2["local"]["email"]["recipient"] == "local@outlook.com"

    # 3) Environment variables take highest priority
    monkeypatch.setenv("DIGEST_RECIPIENT", "env@outlook.com")
    monkeypatch.setenv("OPENALEX_API_KEY", "test-oa-key")
    cfg3 = load_config(base_cfg)
    assert cfg3["local"]["email"]["recipient"] == "env@outlook.com"
    assert cfg3["local"]["email"]["subject_prefix"] == "[本地]"
    assert cfg3["local"]["openalex_api_key"] == "test-oa-key"


def test_resolve_today_respects_timezone() -> None:
    sh_date = resolve_today({"profile": {"timezone": "Asia/Shanghai"}})
    assert isinstance(sh_date, date)
    fallback_date = resolve_today({"profile": {"timezone": "Invalid/Timezone"}})
    assert fallback_date == date.today()


def test_tier1_strict_priority_security_gate_and_tier2_cap() -> None:
    scoring_cfg = {
        "core_ros2_dds_terms": ["ros2", "fast dds", "nav2", "embodied ai"],
        "tier1_target_terms": ["ros2", "fast dds", "nav2", "embodied ai", "robot", "uav", "px4"],
        "security_bug_terms": ["vulnerability", "fuzzing", "logic bug", "program repair"],
        "high_priority_terms": ["ros2", "fast dds", "fuzzing", "logic bug", "vulnerability"],
        "medium_priority_terms": ["oracle", "state machine"],
        "negative_terms": ["survey", "sandbox"],
        "tier1_bonus": 22.0,
        "core_ros2_dds_bonus": 16.0,
        "tier2_penalty": 10.0,
        "missing_security_signal_penalty": 24.0,
    }
    empty_seen = build_seen_index({"version": 1, "papers": []})

    p_ros2_sec = PaperCandidate(
        id="arxiv:2611.00001",
        title="FastDDSFuzz: Finding Logic Bugs in ROS2 and Fast DDS",
        abstract="Stateful fuzzing for ROS2 middleware.",
        published_date="2026-11-20",
    )
    p_uav_sec = PaperCandidate(
        id="arxiv:2611.00002",
        title="PX4BugFinder: Fuzzing UAV Autopilot Logic Bugs",
        abstract="Fuzzing PX4 drone controllers.",
        published_date="2026-11-18",
    )
    p_non_sec_robot = PaperCandidate(
        id="arxiv:2612.00003",
        title="MOSAIC-VLA: Merged Visual Tokens for Robot Manipulation",
        abstract="A fast robot policy with visual tokens and image patches.",
        published_date="2026-12-01",
    )
    p_tier2_high = PaperCandidate(
        id="doi:10.1145/tier2.1",
        title="Generic Web Protocol Fuzzing for Logic Bug Discovery",
        abstract="Fuzzing web applications and finding vulnerability and logic bug with oracle.",
        is_top_venue=True,
        citations=50,
        published_date="2026-12-05",
    )
    p_tier2_second = PaperCandidate(
        id="doi:10.1145/tier2.2",
        title="Another Generic Stateful Fuzzing Framework for Cloud Servers",
        abstract="Fuzzing cloud servers for logic bug and vulnerability discovery with state machine oracle.",
        is_top_venue=True,
        citations=40,
        published_date="2026-12-04",
    )

    # When Tier 1 < tier1_sufficient_count, Tier 1 still strictly beats Tier 2, non-security VLA is dropped, and Tier 2 is capped
    merged = merge_and_dedupe(
        [p_tier2_high, p_tier2_second, p_non_sec_robot, p_uav_sec, p_ros2_sec],
        seen_index=empty_seen,
        scoring_cfg=scoring_cfg,
        limit=10,
        today=date(2026, 12, 10),
        tag_tiers=True,
        max_tier2_fallback=1,
        tier1_sufficient_count=4,
    )
    ids = [p.id for p in merged]
    assert "arxiv:2612.00003" not in ids  # Non-security VLA paper dropped by security gate
    assert ids[0] == "arxiv:2611.00001"  # Core ROS2/DDS paper ranks #1
    assert ids[1] == "arxiv:2611.00002"  # UAV Tier 1 ranks #2 ahead of high-citation Tier 2
    assert len([p for p in merged if p.tier == "tier2"]) == 1  # Capped at max_tier2_fallback=1

    # When Tier 1 >= tier1_sufficient_count, Tier 2 is suppressed completely
    merged_no_t2 = merge_and_dedupe(
        [p_tier2_high, p_uav_sec, p_ros2_sec],
        seen_index=empty_seen,
        scoring_cfg=scoring_cfg,
        limit=10,
        today=date(2026, 12, 10),
        tag_tiers=True,
        max_tier2_fallback=2,
        tier1_sufficient_count=2,
    )
    assert all(p.tier == "tier1" for p in merged_no_t2)


def test_named_profile_config_isolation_and_domain_signal_gate(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("src.paper_digest.PROJECT_ROOT", tmp_path)
    upload_dir = tmp_path / "upload"
    upload_dir.mkdir(parents=True, exist_ok=True)
    default_upload = upload_dir / "config.local.yaml"
    default_upload.write_text('email:\n  recipient: "default@outlook.com"\n', encoding="utf-8")
    em_upload = upload_dir / "config.em-spectrum.local.yaml"
    em_upload.write_text(
        'email:\n  recipient: "gf@qq.com"\n  subject_prefix: "[电磁频谱精读]"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr("src.paper_digest.DEFAULT_UPLOAD_LOCAL_CONFIG", default_upload)

    prof_dir = tmp_path / "profiles" / "em-spectrum"
    prof_dir.mkdir(parents=True, exist_ok=True)
    (prof_dir / "config.yaml").write_text(
        'profile:\n  id: "em-spectrum"\n  timezone: "Asia/Shanghai"\n',
        encoding="utf-8",
    )

    for var in (
        "DIGEST_LOCAL_CONFIG",
        "DIGEST_EM_SPECTRUM_LOCAL_CONFIG",
        "DIGEST_RECIPIENT",
        "DIGEST_EM_SPECTRUM_RECIPIENT",
        "DIGEST_EM_SPECTRUM_SUBJECT_PREFIX",
        "DIGEST_EM_SPECTRUM_GMAIL_ACCOUNT",
    ):
        monkeypatch.delenv(var, raising=False)

    # Setting default DIGEST_RECIPIENT must NOT leak into em-spectrum profile
    monkeypatch.setenv("DIGEST_RECIPIENT", "default-env@outlook.com")
    cfg = load_config(profile="em-spectrum")
    assert cfg["local"]["email"]["recipient"] == "gf@qq.com"
    assert cfg["local"]["email"]["subject_prefix"] == "[电磁频谱精读]"

    # Profile-scoped env var overrides profile upload config
    monkeypatch.setenv("DIGEST_EM_SPECTRUM_RECIPIENT", "override@qq.com")
    cfg2 = load_config(profile="em-spectrum")
    assert cfg2["local"]["email"]["recipient"] == "override@qq.com"

    # Generic core_focus_terms + required_domain_signal_terms filter off-topic UAV hardware papers
    scoring_cfg = {
        "core_focus_terms": ["radio environment map", "spectrum cartography", "situational awareness"],
        "tier1_target_terms": ["uav", "drone", "radio environment map", "spectrum sensing"],
        "required_domain_signal_terms": ["spectrum", "radio environment map", "situational awareness", "fusion"],
        "high_priority_terms": ["uav", "radio environment map", "fusion"],
        "medium_priority_terms": ["spatio-temporal"],
        "negative_terms": ["patch antenna", "survey"],
    }
    p_em_core = PaperCandidate(
        id="doi:10.1109/tccn.2026.1",
        title="Cooperative Multi-UAV Radio Environment Map Construction via Spatio-Temporal Fusion",
        abstract="UAV swarm spectrum cartography and electromagnetic situational awareness.",
        is_top_venue=True,
        published_date="2026-11-15",
    )
    p_uav_hw = PaperCandidate(
        id="doi:10.1109/tap.2026.2",
        title="Compact Microstrip Patch Antenna Design for UAV Airframes",
        abstract="High-gain patch antenna fabrication for small drones.",
        published_date="2026-11-20",
    )
    res = merge_and_dedupe(
        [p_uav_hw, p_em_core],
        seen_index=build_seen_index({"version": 1, "papers": []}),
        scoring_cfg=scoring_cfg,
        limit=10,
        today=date(2026, 12, 10),
        tag_tiers=True,
    )
    assert [p.id for p in res] == ["doi:10.1109/tccn.2026.1"]


def test_fuzzing_dual_gate_and_multistage_lookback() -> None:
    from src.paper_digest import _parse_lookback_stages

    assert _parse_lookback_stages({"lookback_stages_days": [365, 730, 1095]}, 365, 730) == [365, 730, 1095]
    assert _parse_lookback_stages({"lookback_days": 90, "relaxed_lookback_days": 180}, 90, 180) == [90, 180]

    cfg = load_config()
    scoring_cfg = cfg["scoring"]
    empty_seen = build_seen_index({"version": 1, "papers": []})

    p_ros2_fuzz = PaperCandidate(
        id="doi:10.1145/ros2fuzz.2026",
        title="DDSFuzz: Stateful Protocol Fuzzing for ROS 2 Fast DDS Logic Bugs",
        abstract="Fuzzing Fast DDS and ROS2 middleware uncovers 9 logic flaws using a behavioral oracle.",
        is_top_venue=True,
        published_date="2026-08-01",
    )
    p_vla_trap = PaperCandidate(
        id="arxiv:2611.99901",
        title="EnvTrap: Revealing the Environment-Only Attack Surface in Embodied AI",
        abstract="Moving objects triggers adversarial failures in embodied VLA agents.",
        published_date="2026-11-23",
    )
    p_cbf_filter = PaperCandidate(
        id="arxiv:2610.99902",
        title="Not an Accident: Exploiting Safety Filter Inadequacy in Humanoid Robots",
        abstract="Bypassing control barrier function safety filters on humanoid robots.",
        published_date="2026-10-20",
    )
    p_can_xl = PaperCandidate(
        id="usenix26:canxl",
        title="A Formal Security Analysis of CAN XL",
        abstract="Formal verification of CAN XL automotive bus using model checking.",
        is_top_venue=True,
        published_date="2026-08-01",
    )

    merged = merge_and_dedupe(
        [p_vla_trap, p_cbf_filter, p_can_xl, p_ros2_fuzz],
        seen_index=empty_seen,
        scoring_cfg=scoring_cfg,
        limit=10,
        today=date(2026, 12, 11),
        tag_tiers=True,
    )
    assert [p.id for p in merged] == ["doi:10.1145/ros2fuzz.2026"]


def test_parse_gmail_digest_messages_blocks_duplicates() -> None:
    from src.paper_digest import parse_gmail_digest_messages

    sample_gmail = """--- Message 1 ---
Subject: [论文精读] 2026-12-14 ROS2回调轨迹与自动驾驶Fuzz
Date: Sun, 13 Dec 2026 15:03:27 -0800 (PST)
---
<h3>1. 【方法迁移】Enhancing ROS System Fuzzing through Callback Tracing（R2D2）</h3>
<ul>
<li><strong>元信息</strong>：ISSTA 2024 · <a href="https://doi.org/10.1145/3650212.3652111">论文</a> · 暂未开源</li>
</ul>
<h3>2. RoboDx: Repair and Diagnosis of Faults in Robot Software</h3>
<ul>
<li><strong>元信息</strong>：arXiv 2026-11 · <a href="https://arxiv.org/abs/2611.23816">论文</a></li>
</ul>
<ul>
<li><strong><a href="https://github.com/Adyansh04/grove-g1">Unitree G1 开源 ROS 2 Jazzy 全栈框架</a></strong>：简讯正文。</li>
</ul>
"""
    parsed = parse_gmail_digest_messages(sample_gmail)
    assert len(parsed) == 3
    assert parsed[0]["title"] == "Enhancing ROS System Fuzzing through Callback Tracing"
    assert parsed[0]["doi"] == "10.1145/3650212.3652111"
    assert parsed[0]["digest_date"] == "2026-12-14"
    assert parsed[1]["arxiv_id"] == "2611.23816"
    assert parsed[2]["url"] == "https://github.com/Adyansh04/grove-g1"

    seen_idx = build_seen_index({"version": 1, "papers": parsed})
    assert is_seen(
        PaperCandidate(
            id="cr:r2d2",
            title="Enhancing ROS System Fuzzing through Callback Tracing",
            doi="10.1145/3650212.3652111",
        ),
        seen_idx,
    )
    assert is_seen(
        PaperCandidate(
            id="arxiv:2611.23816",
            title="RoboDx: Repair and Diagnosis of Faults in Robot Software",
            arxiv_id="2611.23816",
        ),
        seen_idx,
    )






