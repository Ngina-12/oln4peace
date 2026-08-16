const sharp = require('sharp'); //
const path = require('path'); //[cite: 1]

// The directory where your files are located
const BASE_DIR = 'C:\\Users\\Administrator\\oln4peace\\static\\desktop\\images';

// Add your specific SVG filenames to this array[cite: 1]
const images = [
  'cwbackground.svg',
  'entroducingtitlec1left.svg',
  'entroducingtitlec1right.svg',
  'entroducingtitlec2left.svg',
  'filmbackground.svg',
  'mainyoutube.svg',
  'Merangel108popup.svg',
  'merangelbackground.svg',
  'messengersfromjahc1left.svg',
  'messengersfromjahc1right.svg',
  'messengersfromjahc2left.svg',
  'messengersfromjahc2right.svg',
  'musicbackground.svg',
  'musicbg.svg',
  'poembook.svg',
  'portalbg.svg',
  'portalin2.svg',
  'portalonelovenation.svg',
  'rainbowsendbackground.svg',
  'rainbowsendfooterimage2.svg',
  'responsebackground.svg',
  'shopshirt.svg',
  'TheAbsoluteEndofEvil.svg',
  'TheGrandRemonstrance.svg',
  'WereOutOut.svg',
];

/**
 * Converts an SVG to WebP with settings optimized for high clarity and low size.
 * - density: 300        → Renders the vector graphic at high resolution before compression.
 * - quality: 85         → High-quality lossy compression (drastically reduces size vs lossless).
 * - effort: 6           → Slower encode, smallest possible file size.
 * - smartSubsample      → Improves quality of sharp edges and text in lossy WebP.
 * @param {string} file - The input filename
 */
const convertSvgToWebp = async (file) => {
  const fullPath = path.join(BASE_DIR, file);
  const output = fullPath.replace(/\.svg$/i, '.webp');

  try {
    // Note: We pass { density: 300 } into the sharp() constructor to render 
    // the SVG sharply before it becomes a pixel grid.
    const info = await sharp(fullPath, { density: 300 })
      .withMetadata(false)                          
      .webp({
        quality: 85,          
        effort: 6,            //[cite: 1]
        smartSubsample: true, 
        lossless: false       
      })
      .toFile(output);

    console.log(`✅ ${file} → ${path.basename(output)} (${(info.size / 1024).toFixed(2)} KB)`);
  } catch (err) {
    console.error(`❌ Error converting ${file}:`, err.message); //[cite: 1]
  }
};

// Process in batches of 2 to avoid memory spikes on large images[cite: 1]
const CONCURRENCY = 2; //[cite: 1]

const runBatched = async (items, fn, limit) => { //[cite: 1]
  for (let i = 0; i < items.length; i += limit) { //[cite: 1]
    await Promise.all(items.slice(i, i + limit).map(fn)); //[cite: 1]
  }
};

runBatched(images, convertSvgToWebp, CONCURRENCY) //[cite: 1]
  .then(() => console.log('\n--- All conversions finished! ---')) //[cite: 1]
  .catch(err => console.error('A critical error occurred:', err)); //[cite: 1]