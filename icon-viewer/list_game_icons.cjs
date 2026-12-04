const fs = require('fs');
const path = require('path');
const { globSync } = require('glob');

const COLLECTIONS_ROOT = path.resolve(__dirname, '../collections');
const GAME_ICONS_PATH = path.join(COLLECTIONS_ROOT, 'game-icons');

function generateList() {
    console.log(`Scanning: ${GAME_ICONS_PATH}`);
    
    if (!fs.existsSync(GAME_ICONS_PATH)) {
        console.error('Error: /collections/game-icons directory not found.');
        return;
    }

    // Find all SVGs recursively
    const files = globSync('**/*.svg', { cwd: GAME_ICONS_PATH, posix: true });
    
    // Sort them for consistency
    files.sort();

    // Map to unique names by appending a suffix for duplicates
    const nameCounts = new Map();
    const iconNames = files.map(file => {
        const name = path.basename(file, '.svg');
        const count = nameCounts.get(name) || 0;
        nameCounts.set(name, count + 1);
        return count === 0 ? name : `${name}_${count}`;
    });

    // Output to a file
    const outputPath = path.join(__dirname, 'game_icons_list.txt');
    fs.writeFileSync(outputPath, iconNames.join('\n'), 'utf8');

    console.log(`Successfully generated list of ${files.length} icons.`);
    console.log(`List saved to: ${outputPath}`);
}

generateList();
