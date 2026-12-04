"""Command-line measure of corpus difficulty."""

import json

import pytest

from actadoc.generation import CORPUS_VERSION, DocumentType, generate_documents, write_corpus
from scripts.corpus_difficulty import main, read_corpus


def write(directory, seed, n=4):
    for doc_type in DocumentType:
        write_corpus(generate_documents(doc_type, n=n, seed=seed), directory / doc_type.value)
    return directory


def tables_are_valid(out):
    for table in out.split("\n\n"):
        rows = [line for line in table.splitlines() if line.startswith("|")]
        assert len({row.count("|") for row in rows}) <= 1


def test_report_on_generated_documents(capsys):
    assert main(["--n", "4", "--lengths", "5", "--excerpts", "2"]) == 0
    out = capsys.readouterr().out
    assert f"corpus version {CORPUS_VERSION}" in out
    assert "12 training and 12 held-out documents" in out
    for row in ("| `lease` |", "| Full document |", "| 5 consecutive words |"):
        assert row in out
    assert "--n 4 --train-seed 1 --test-seed 42 --lengths 5 --excerpts 2" in out
    tables_are_valid(out)


def test_report_on_documents_read_from_disk(tmp_path, capsys):
    train, test = write(tmp_path / "train", 1), write(tmp_path / "test", 2)
    assert main(["--train-dir", str(train), "--test-dir", str(test), "--lengths", "3"]) == 0
    out = capsys.readouterr().out
    assert f"corpus version {CORPUS_VERSION}, read from" in out
    assert "| 3 consecutive words |" in out
    tables_are_valid(out)


def test_files_without_corpus_version_are_corpus_1_0(tmp_path):
    directory = write(tmp_path / "old", 1, n=1)
    for path in directory.rglob("*.json"):
        truth = json.loads(path.read_text(encoding="utf-8"))
        del truth["corpus_version"]
        path.write_text(json.dumps(truth), encoding="utf-8")
    (directory / "lease" / "lease-00000.scan.json").write_text("{}", encoding="utf-8")
    samples, version = read_corpus(directory)
    assert version == "1.0"
    assert sorted(doc_type for doc_type, _ in samples) == sorted(t.value for t in DocumentType)


def test_empty_or_mixed_folders_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="no document"):
        read_corpus(tmp_path)
    directory = write(tmp_path / "mixed", 1, n=1)
    path = directory / "lease" / "lease-00000.json"
    truth = json.loads(path.read_text(encoding="utf-8"))
    truth["corpus_version"] = "1.0"
    path.write_text(json.dumps(truth), encoding="utf-8")
    with pytest.raises(ValueError, match="several corpus versions"):
        read_corpus(directory)


def test_training_and_test_folders_go_together(tmp_path):
    with pytest.raises(SystemExit):
        main(["--train-dir", str(tmp_path)])


def test_training_and_test_versions_must_match(tmp_path):
    train = write(tmp_path / "train", 1, n=1)
    test = write(tmp_path / "test", 2, n=1)
    for path in test.rglob("*.json"):
        truth = json.loads(path.read_text(encoding="utf-8"))
        truth["corpus_version"] = "9.9"
        path.write_text(json.dumps(truth), encoding="utf-8")
    with pytest.raises(SystemExit):
        main(["--train-dir", str(train), "--test-dir", str(test)])
