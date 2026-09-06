const sharp = require('sharp'); 
const path = require('path'); 

// The directory where your files are located
const BASE_DIR = 'C:\\Users\\Administrator\\oln4peace\\static\\mobile\\Merangel';

// Add your specific SVG filenames to this array
const images = [
  'Merangel108popup.svg',
  'androglyphcodexpopuptext.svg',
  'kaleidoscopicfractalspopup.svg',
  'kaleidoscopicfractalspopuptext.svg',
  'prayer4peacewallpopuptext.svg',
  'prayer4peacewallpopupcontainer.svg',
  'MerangelKalyanipopupcontainer.svg',
  'MerangelKalyanipopuptext.svg',
  'divinemagic2settext.svg',
  'divinemagic2setpopup.svg',
  'miscellaneouspopuptext.svg',
  'perfectharmonypopupcontainer.svg',
  'perfectharmonypopuptext.svg',
  'MerangelKalyanipopupcontainer.svg',
  'MerangelKalyanipopuptext.svg',
  'motherofthemosthigh.svg',
  'utilitybluecontainer.svg',
  'zoominspopup.svg',
  'mdmaapopup.svg',
  'thenewearthseasonmixpopup.svg',
  'MerangelKalyani.svg',
  'Merangellogo.svg',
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