from f1paper.history import clear, load_recent, record_used


def test_history_starts_empty_and_caps_recent_hashes(tmp_path):
    assert load_recent(tmp_path) == set()

    record_used(tmp_path, "hash_a", max_size=2)
    record_used(tmp_path, "hash_b", max_size=2)
    record_used(tmp_path, "hash_c", max_size=2)

    assert load_recent(tmp_path) == {"hash_b", "hash_c"}

    clear(tmp_path)
    assert load_recent(tmp_path) == set()
    assert not (tmp_path / "history.json").exists()


def test_history_ignores_corrupt_file_then_records(tmp_path):
    (tmp_path / "history.json").write_text("{", encoding="utf-8")

    assert load_recent(tmp_path) == set()

    record_used(tmp_path, "hash_z", max_size=3)
    assert load_recent(tmp_path) == {"hash_z"}
