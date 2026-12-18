import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("find_proxy", Path(__file__).resolve().parents[2] / "scripts" / "find_proxy.py")
find_proxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(find_proxy)

SAMPLE = '{"proxies":[{"proxy":"http://1.2.3.4:8080","protocol":"http"},{"proxy":"socks5://5.6.7.8:1080"},{"proxy":"http://1.2.3.4:8080"}],"note":"ftp://9.9.9.9:21"}'


def test_extracts_unique_proxy_urls_from_json_or_text():
    assert find_proxy.extract(SAMPLE) == ["http://1.2.3.4:8080", "socks5://5.6.7.8:1080"]
    assert find_proxy.extract("a\nsocks4://10.0.0.1:9050\nnot a proxy") == ["socks4://10.0.0.1:9050"]


def test_write_env_replaces_only_the_proxy_line(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("SECRET_KEY=abc\nNEWS_PROXY=http://old:1\nNEWS_OFFLINE=0\n")
    monkeypatch.setattr(find_proxy, "ENV_FILE", env)
    find_proxy.write_env("http://1.2.3.4:8080")
    assert env.read_text().splitlines() == ["SECRET_KEY=abc", "NEWS_OFFLINE=0", "NEWS_PROXY=http://1.2.3.4:8080"]
