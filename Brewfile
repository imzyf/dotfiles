# Upstream copy: .chezmoitemplates/homebrew/upstream.Brewfile
upstream_brewfile = File.join(__dir__, ".chezmoitemplates/homebrew/upstream.Brewfile")
instance_eval(File.read(upstream_brewfile), upstream_brewfile)

# Upstream entries this machine does not install. A name upstream no longer lists fails the bundle,
# so a rename or removal upstream cannot leave a stale exclusion here.
{
  tap: ["inngest/tap", "resend/cli"],
  brew: ["resend/cli/resend"],
  cask: ["inngest", "input-source-pro", "squirrel-app"],
  mas: ["Bob", "Xnip"],
}.each do |type, names|
  names.each do |name|
    next if entries.reject! { |entry| entry.type == type && entry.name == name }

    raise "#{upstream_brewfile} no longer has #{type} \"#{name}\"; update the override in Brewfile"
  end
end

tap "shaharia-lab/tap"

# General-purpose scripting language
brew "php"
# Dependency Manager for PHP
brew "composer"
# Small git utilities
brew "git-extras"
# Open source programming language to build simple/reliable/efficient software
brew "go"
# Feature-rich interactive Jira CLI
brew "jira-cli"
# Slack CLI - Interact with Slack from command line
brew "shaharia-lab/tap/slackcli", trusted: true
# Process YAML, JSON, XML, CSV and properties documents from the CLI
brew "yq"
# Tool to flash OS images to SD cards & USB drives
cask "balenaetcher"
# Desktop password and login vault
cask "bitwarden"
# Continuation of Clash Verge - A Clash Meta GUI based on Tauri
cask "clash-verge-rev"
# Universal database tool and SQL client
cask "dbeaver-community"
# GIT client
cask "fork"
# Free and open-source media player
cask "iina"
# Tool to optimise images to a smaller size
cask "imageoptim"
# Open-source keystroke visualiser
cask "keycastr"
# App to write, plan, collaborate, and get organised
cask "notion"
# Command-line interface for Notion
cask "notion-cli"
# Knowledge base that works on top of a local folder of plain text Markdown files
cask "obsidian"
# Open source, cross-platform, and extensible code editor
cask "openineditor-lite"
# Open source terminal emulator for macOS
cask "openinterminal-lite"
# Chinese music streaming application
cask "qqmusic"
# Unpacks archive files
cask "the-unarchiver"
# Text input app from WeChat team for Chinese users
cask "wetype"
# Youdao Dictionary
cask "youdaodict"
mas "Xcode", id: 497799835
