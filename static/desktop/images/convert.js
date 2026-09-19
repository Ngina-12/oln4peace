const sharp = require('sharp'); 
const path = require('path'); 

// The directory where your files are located
const BASE_DIR = 'C:\\Users\\Administrator\\oln4peace\\static\\mobile\\images';

// Add your specific SVG filenames to this array
const images = [
  'uk1.svg',
  'uk2.svg',
  'uk3.svg',
  'uk4.svg',
  'uk5.svg',
  'uk6.svg',
  'uk7.svg',
  'uk8.svg',
  'uk9.svg',
  'uk10.svg',
  'uk11.svg',
  'uk12.svg',
  'uk13.svg',
  'uk14.svg',
  'uk15.svg',
  'uk16.svg',
  'uk17.svg',
  'uk18.svg',
  'uk19.svg',
  'uk20.svg',
  'uk21.svg',
  'uk23.svg',
  'uk22.svg',
  'kenya1.svg',
  'kenya2.svg',
  'kenya3.svg',
  'kenya4.svg',
  'kenya5.svg',
  'kenya6.svg',
  'kenya7.svg',
  'kenya8.svg',
  'kenya9.svg',
  'kenya10.svg',
  'kenya11.svg',
  'kenya12.svg',
  'kenya13.svg',
  'kenya14.svg',
  'kenya15.svg',
  'kenya16.svg',
  'kenya17.svg',
  'kenya18.svg',
  'kenya19.svg',
  'kenya20.svg',
  'kenya21.svg',
  'kenya22.svg',
  'kenya23.svg',
  'kenya24.svg',
  'kenya25.svg',
  'kenya26.svg',

];

const MAX_DIMENSION = 8192;

/**
 * Converts an SVG to WebP with settings optimized for high clarity and low size.
 * @param {string} file - The input filename
 */
const convertSvgToWebp = async (file) => {
  const fullPath = path.join(BASE_DIR, file);
  const output = fullPath.replace(/\.svg$/i, '.webp');

  try {
    // 1. Lowered density to 144 (2x Retina scale) to prevent initial memory spikes.
    const info = await sharp(fullPath, { density: 144 })
      // 2. The safety buffer constraint.
      .resize({
        width: MAX_DIMENSION,
        height: MAX_DIMENSION,
        fit: 'inside',             // Scales the image down to fit within 8192x8192, preserving aspect ratio.
        withoutEnlargement: true   // Prevents small images from being stretched up to 8192px.
      })
      .withMetadata(false)                          
      .webp({
        quality: 85,          
        effort: 6,            
        smartSubsample: true, 
        lossless: false       
      })
      .toFile(output);

    console.log(`✅ ${file} → ${path.basename(output)} (${(info.size / 1024).toFixed(2)} KB)`);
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

runBatched(images, convertSvgToWebp, CONCURRENCY) 
  .then(() => console.log('\n--- All conversions finished! ---')) 
  .catch(err => console.error('A critical error occurred:', err));