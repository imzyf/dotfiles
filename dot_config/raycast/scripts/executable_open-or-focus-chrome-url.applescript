#!/usr/bin/osascript

# @raycast.schemaVersion 1
# @raycast.title Open or Focus URL in Chrome
# @raycast.mode silent
# @raycast.argument1 { "type": "text", "placeholder": "URL" }

# A tab counts as open when its URL is the argument or continues it with a
# path, query string, or fragment, so a page that has since gained a query
# string or fragment is still reused, while a tab on `.../DEV-123` does not
# match the argument `.../DEV-12`.
#
# A reused tab is reloaded so it shows current content instead of what it
# loaded when it was first opened.
on run argv
	set targetURL to item 1 of argv
	set targetLength to length of targetURL
	tell application "Google Chrome"
		repeat with w in windows
			set i to 0
			repeat with t in tabs of w
				set i to i + 1
				set tabURL to URL of t
				if tabURL starts with targetURL then
					if length of tabURL = targetLength or character (targetLength + 1) of tabURL is in {"/", "?", "#", "&"} then
						reload t
						set active tab index of w to i
						set index of w to 1
						activate
						return
					end if
				end if
			end repeat
		end repeat
		open location targetURL
		activate
	end tell
end run
