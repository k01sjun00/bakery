# Font Awesome (vendored)

`static/wagtailfontawesome/` is copied byte-for-byte from the `wagtailfontawesome` 1.1.4 package
(https://gitlab.com/alexgleason/wagtailfontawesome, MIT License, Alex Gleason).

It contains Font Awesome 4.7.0 by Dave Gandy (http://fontawesome.io):
font files under the SIL OFL 1.1, CSS under the MIT License (see the header of each CSS file).

It was moved into this repository because the original package no longer loads on Wagtail 5+
(it imports `wagtail.core` and `pkg_resources`). URLs and template tag names are unchanged.
