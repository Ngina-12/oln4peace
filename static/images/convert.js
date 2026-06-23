const sharp = require('sharp');
const path = require('path');

// Add your filenames to this array
const images = [
  'show1.png',
  'show2.png',
  'show3.png',
  'show4.png',
  'show5.png',
  'show6.png',
  'show7.png',
  'show8.png',
  'show9.png',
  'show10.png',
  'show11.png',
  'show12.png',
  'show13.png',

];

/**
 * Converts a PNG to WebP with settings optimized for text/graphic clarity.
 * - lossless: true        → pixel-perfect reproduction (best for text & logos)
 * - effort: 6             → slower encode, smaller file, no quality trade-off
 * - Pre-sharpen pass      → preserves fine text edges before WebP compression
 * - Strip metadata        → removes EXIF/ICC bloat unnecessary for web assets
 * @param {string} file - The input filename
 */
const convertToWebp = async (file) => {
  const output = file.replace(path.extname(file), '.webp');

  try {
    const info = await sharp(file)
      .sharpen({ sigma: 0.5, m1: 0.5, m2: 0.2 }) // subtle pre-sharpen for text edges
      .withMetadata(false)                          // strip EXIF / colour profiles
      .webp({
        lossless: true,   // pixel-perfect — ideal for text, logos, and flat graphics
        effort: 6,        // 0–6; higher = better compression, slower encode
      })
      .toFile(output);

    console.log(`✅ ${file} → ${output} (${(info.size / 1024).toFixed(2)} KB)`);
  } catch (err) {
    console.error(`❌ Error converting ${file}:`, err.message);
  }
};

// Process in batches of 2 to avoid memory spikes on large images
const CONCURRENCY = 2;

const runBatched = async (items, fn, limit) => {
  for (let i = 0; i < items.length; i += limit) {
    await Promise.all(items.slice(i, i + limit).map(fn));
  }
};

runBatched(images, convertToWebp, CONCURRENCY)
  .then(() => console.log('\n--- All conversions finished! ---'))
  .catch(err => console.error('A critical error occurred:', err));