"""The image of the composed stack is named after its build files: an image from an older pin is never used."""

import os
import re
import shutil
import types

import composed_image


def _copy(tmp_path):
    for f in (composed_image.DOCKERFILE, *composed_image.COPIED):
        os.makedirs(tmp_path / os.path.dirname(f), exist_ok=True)
        shutil.copy(os.path.join(composed_image.HERE, f), tmp_path / f)
    return tmp_path


def test_the_tag_follows_every_file_the_image_is_built_from(tmp_path):
    d = _copy(tmp_path)
    assert composed_image.tag(d) == composed_image.tag()
    assert re.fullmatch(r"dbbench:composed-[0-9a-f]{12}", composed_image.tag())
    seen = {composed_image.tag(d)}
    for f in (composed_image.DOCKERFILE, *composed_image.COPIED):
        with open(d / f, "a") as fh:
            fh.write("# moved\n")
        seen.add(composed_image.tag(d))
    assert len(seen) == 3


def test_every_file_the_dockerfile_copies_from_the_context_is_in_the_tag():
    text = open(os.path.join(composed_image.HERE, composed_image.DOCKERFILE), encoding="utf-8").read()
    copied = re.findall(r"^(?:COPY|ADD) (?!--from)(\S+) ", text, re.M)
    assert tuple(copied) == composed_image.COPIED


def test_build_makes_the_image_only_when_it_is_missing(monkeypatch, capsys):
    calls, there = [], []
    monkeypatch.setattr(composed_image, "present", lambda: bool(there))
    monkeypatch.setattr(composed_image, "build", lambda: calls.append(1) or there.append(1))
    assert composed_image.main([]) == 1 and calls == []  # without `build`: only the answer
    assert composed_image.main(["build"]) == 0 and calls == [1]
    assert composed_image.main(["build"]) == 0 and calls == [1]
    assert capsys.readouterr().out.split() == [composed_image.tag()] * 3


def test_build_uses_the_tag_and_the_dockerfile():
    seen = []
    ok = composed_image.build(run=lambda a, **k: seen.append(a) or types.SimpleNamespace(returncode=0))
    assert ok and composed_image.tag() in seen[0] and seen[0][-1] == composed_image.HERE
