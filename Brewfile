upstream_brewfile = File.join(__dir__, ".chezmoitemplates/homebrew/upstream.Brewfile")
instance_eval(File.read(upstream_brewfile), upstream_brewfile)

# Upstream entries this machine does not install. A name upstream no longer lists fails the bundle,
# so a rename or removal upstream cannot leave a stale exclusion here.
{
  tap: ["inngest/tap", "resend/cli"],
  brew: ["mas", "resend/cli/resend"],
  cask: ["inngest", "input-source-pro", "squirrel-app"],
}.each do |type, names|
  names.each do |name|
    next if entries.reject! { |entry| entry.type == type && entry.name == name }

    raise "#{upstream_brewfile} no longer has #{type} \"#{name}\"; update the override in Brewfile"
  end
end

# This machine installs nothing through mas, including App Store apps upstream adds later.
entries.reject! { |entry| entry.type == :mas }

# General-purpose scripting language
brew "php"
# Dependency Manager for PHP
brew "composer"
# Desktop password and login vault
cask "bitwarden"
# Continuation of Clash Verge - A Clash Meta GUI based on Tauri
cask "clash-verge-rev"
# Universal database tool and SQL client
cask "dbeaver-community"
# GIT client
cask "fork"
# Knowledge base that works on top of a local folder of plain text Markdown files
cask "obsidian"
# Chinese music streaming application
cask "qqmusic"
# Unpacks archive files
cask "the-unarchiver"
# Free messaging and calling application
cask "wechat"
# Text input app from WeChat team for Chinese users
cask "wetype"
# Youdao Dictionary
cask "youdaodict"
