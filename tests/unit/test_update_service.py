from typogrammar_translate.services import update_service as us


def test_parse_version():
    assert us.parse_version("v1.2.3") == (1, 2, 3)
    assert us.parse_version("1.10.0") > us.parse_version("1.9.9")
    assert us.parse_version("garbage") == (0,)


def test_parse_release():
    info = us.parse_release({"tag_name": "v1.1.0", "html_url": "https://github.com/x/y/releases/1"}, "1.0.0")
    assert info.update_available and info.latest == "1.1.0"
    same = us.parse_release({"tag_name": "v1.0.0"}, "1.0.0")
    assert not same.update_available
    assert same.url == us.RELEASES_PAGE


def test_untrusted_release_url_replaced():
    info = us.parse_release({"tag_name": "v9", "html_url": "https://evil.example.com"}, "1.0.0")
    assert info.url == us.RELEASES_PAGE


def test_endpoint_is_fixed_https_github():
    assert us.RELEASES_API.startswith("https://api.github.com/repos/")
