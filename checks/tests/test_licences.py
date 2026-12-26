import io

import licences
import pytest


@pytest.mark.parametrize("licence", ["MIT", "MIT AND ISC", "GPL-2.0-only OR MIT", "(MIT OR Apache-2.0)"])
def test_licences_that_fit(licence: str) -> None:
    assert licences.fits(licence)


@pytest.mark.parametrize("licence", ["GPL-2.0-only", "MIT AND Proprietary", "none named", "UNLICENSED", ""])
def test_licences_that_do_not_fit_or_are_not_known(licence: str) -> None:
    assert not licences.fits(licence)


def test_a_web_package_with_a_wrong_licence_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        "sys.stdin", io.StringIO('{"MIT": [{"name": "good"}], "SSPL-1.0": [{"name": "bad"}]}')
    )
    assert licences.main(["--web"]) == 1
    assert capsys.readouterr().out == "bad: SSPL-1.0 is not known to fit AGPL-3.0\n"


def test_the_installed_packages_fit() -> None:
    assert licences.main([]) == 0
