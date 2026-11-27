class PrForge < Formula
  include Language::Python::Virtualenv

  desc "Token-efficient PR-to-Production agent with Xcode 27 iOS & Ponytail Swift skills"
  homepage "https://github.com/shubhransh-gupta/pr-forge"
  url "https://github.com/shubhransh-gupta/pr-forge/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "c71d72916023fdc3afa297dcc88ac833b8c4639075aedcac29500f74da951737"
  license "MIT"

  depends_on "python@3.11"

  resource "requests" do
    url "https://files.pythonhosted.org/packages/source/r/requests/requests-2.32.3.tar.gz"
    sha256 "55365417734eb18255590a9ff9eb97e9e1da868d4ccd6402399eaf68af20a760"
  end

  resource "rich" do
    url "https://files.pythonhosted.org/packages/source/r/rich/rich-13.9.4.tar.gz"
    sha256 "439594978a49a09530cff7ebc4b5c7103ef57baf48d5ea3184f21d9a2befa63"
  end

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "ponytail-swift", shell_output("#{bin}/pr-forge skills")
  end
end
