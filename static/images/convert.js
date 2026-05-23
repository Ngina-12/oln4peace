const sharp = require('sharp');
const path = require('path');

// Add your filenames to this array
const images = [
     'Coverpage.png',
     'winloseordraw.png',
     'poemOnelovenation.png',
	 'Messengersfromjah.png',
	 'thenewearthseason.png',
	 'Responsetowindrushpoem.png',
	 'overseeingthereturn.png',
     'Evolution.png',
	 'ComeoneComeall.png',
	 'rainbowsbackground.png',
	 'musicmobile.png',
];

/**
 * Converts a PNG to WebP with settings optimized for text clarity.
 * @param {string} file - The input filename
 */
const convertToWebp = async (file) => {
  const output = file.replace(path.extname(file), '.webp');

  try {
    const info = await sharp(file)
      .webp({
        quality: 90,
        lossless: false,
        nearLossless: true
      })
      .toFile(output);

    console.log(`✅ Success: ${file} -> ${output} (${(info.size / 1024).toFixed(2)} KB)`);
  } catch (err) {
    console.error(`❌ Error converting ${file}:`, err.message);
  }
};

// Execute all conversions at once
Promise.all(images.map(file => convertToWebp(file)))
  .then(() => console.log('\n--- All conversions finished! ---'))
  .catch(err => console.error('A critical error occurred:', err));