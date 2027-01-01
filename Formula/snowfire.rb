class Snowfire < Formula
  desc "Snow, a fireplace and New Year's fireworks in your terminal"
  homepage "https://github.com/EngineGames-Development/snowfire"
  url "https://raw.githubusercontent.com/EngineGames-Development/snowfire/v1.0.0/snowfire.py"
  sha256 "2c95287221b85b8529468a251c7078760c82dfb52af8126242fc9131af61a998"
  license "MIT"

  depends_on "python@3.14"

  def install
    inreplace "snowfire.py", %r{\A#!.*$}, "#!#{Formula["python@3.14"].opt_bin}/python3.14"
    bin.install "snowfire.py" => "snowfire"
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/snowfire --version")
  end
end
