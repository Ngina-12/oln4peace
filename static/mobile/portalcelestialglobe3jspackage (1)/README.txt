OLN CELESTIAL PORTAL GLOBE

CONTENTS

portalmobile3js.html
  Updated mobile portal with embedded 1024 x 512 WebP globe texture.

portaldesktop3js.html
  Updated desktop portal with the same embedded globe texture.

portalglobelighting.js
  Separate Three.js lighting module. Place this in static/js/.

olncelestialglobestatic.webp
  Superseded by the approved OLN majestic globe embedded inside both HTML files.

olncelestialglobetexture.webp
  Superseded by the approved OLN majestic texture embedded inside both HTML files.

olnmajesticglobe.webp
  Approved Africa-forward static globe. It is embedded inside both HTML files;
  the standalone copy is included only as a reference.

olnmajesticglobetexture.webp
  Approved 1024 x 512 Three.js texture. It is embedded inside both HTML files;
  the standalone copy is included only as a reference.

portalbendy.webp, merangel.webp, fairylee.webp
  Lossless WebP replacements for the SVG character wrappers.

INSTALLATION PATHS

Mobile images:
  static/mobile/images/portalbendy.webp
  static/mobile/images/merangel.webp
  static/mobile/images/fairylee.webp

Desktop images:
  static/desktop/images/portalbendy.webp
  static/desktop/images/merangel.webp
  static/desktop/images/fairylee.webp

Lighting:
  static/js/portalglobelighting.js

Both the texture and static globe are embedded inside each HTML file, so no
globe-image request is made at page load. The approved static globe is shown
until the first successful Three.js frame. Africa faces forward initially. The
globe eases into one calm revolution every 4 minutes 22 seconds. Reduced-motion
users receive a non-rotating Three.js globe, with the static image retained as
the WebGL fallback.
