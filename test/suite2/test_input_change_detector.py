"""Tests for input_change_detector: hash-based incremental build detection."""

from bash2yaml.commands.input_change_detector import (
    InputChangeDetector,
    get_changed_files,
    mark_compilation_complete,
    needs_compilation,
)


class TestInputChangeDetector:
    def test_new_file_considered_changed(self, tmp_path):
        f = tmp_path / "script.sh"
        f.write_text("echo hello\n")
        detector = InputChangeDetector(tmp_path)
        assert detector.has_file_changed(f) is True

    def test_after_mark_compiled_not_changed(self, tmp_path):
        f = tmp_path / "script.sh"
        f.write_text("echo hello\n")
        detector = InputChangeDetector(tmp_path)
        # First check: changed (no previous hash)
        assert detector.has_file_changed(f) is True
        # Mark compiled
        detector.mark_compiled(tmp_path)
        # Now check again
        assert detector.has_file_changed(f) is False

    def test_modified_file_considered_changed(self, tmp_path):
        f = tmp_path / "script.sh"
        f.write_text("echo hello\n")
        detector = InputChangeDetector(tmp_path)
        detector.mark_compiled(tmp_path)
        # Modify the file
        f.write_text("echo changed\n")
        assert detector.has_file_changed(f) is True

    def test_missing_file_considered_changed(self, tmp_path):
        detector = InputChangeDetector(tmp_path)
        assert detector.has_file_changed(tmp_path / "nonexistent.sh") is True

    def test_needs_compilation_no_files(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        detector = InputChangeDetector(tmp_path)
        # Empty dir: no files means no compilation needed
        result = detector.needs_compilation(input_dir)
        assert result is False

    def test_needs_compilation_with_new_files(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        (input_dir / "script.sh").write_text("echo hi\n")
        detector = InputChangeDetector(tmp_path)
        assert detector.needs_compilation(input_dir) is True

    def test_needs_compilation_false_after_mark(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        (input_dir / "script.sh").write_text("echo hi\n")
        detector = InputChangeDetector(tmp_path)
        detector.mark_compiled(input_dir)
        assert detector.needs_compilation(input_dir) is False

    def test_get_changed_files_returns_list(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        f = input_dir / "script.sh"
        f.write_text("echo hi\n")
        detector = InputChangeDetector(tmp_path)
        changed = detector.get_changed_files(input_dir)
        assert f in changed

    def test_get_changed_files_empty_after_mark(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        (input_dir / "script.sh").write_text("echo hi\n")
        detector = InputChangeDetector(tmp_path)
        detector.mark_compiled(input_dir)
        changed = detector.get_changed_files(input_dir)
        assert changed == []

    def test_cleanup_stale_hashes(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        f = input_dir / "script.sh"
        f.write_text("echo hi\n")
        detector = InputChangeDetector(tmp_path)
        detector.mark_compiled(input_dir)
        # Delete the input file
        f.unlink()
        # Cleanup
        detector.cleanup_stale_hashes(input_dir)
        # Hash file should be gone
        hash_files = list(detector.hash_dir.rglob("*.hash"))
        assert hash_files == []


class TestConvenienceFunctions:
    def test_needs_compilation_function(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        (input_dir / "script.sh").write_text("echo hi\n")
        assert needs_compilation(input_dir) is True

    def test_mark_compilation_complete_function(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        (input_dir / "script.sh").write_text("echo hi\n")
        mark_compilation_complete(input_dir)
        assert needs_compilation(input_dir) is False

    def test_get_changed_files_function(self, tmp_path):
        input_dir = tmp_path / "input"
        input_dir.mkdir()
        f = input_dir / "script.sh"
        f.write_text("echo hi\n")
        changed = get_changed_files(input_dir)
        assert f in changed
