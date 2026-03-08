# Resume fonts (Garamond)

The resume PDF uses **Garamond** at these sizes:

- **Name:** 16pt bold  
- **Section headers** (EDUCATION, SKILLS SUMMARY, WORK EXPERIENCE, PROJECTS): 11pt bold  
- **Body text:** 10.5pt (regular, bold, italic)

## How to use Garamond

### Option A: EB Garamond (free, open source)

1. **Download** the family from Google Fonts:  
   https://fonts.google.com/specimen/EB+Garamond  

2. Click **“Download family”** (ZIP).

3. From the ZIP, copy these **TTF** files into this folder (`fonts/`):

   - `EBGaramond-Regular.ttf`  
   - `EBGaramond-Bold.ttf`  
   - `EBGaramond-Italic.ttf`  

4. **Rename** them so the builder can find them (optional; the code also looks for the `EBGaramond-*` names):

   - `Garamond-Regular.ttf`  
   - `Garamond-Bold.ttf`  
   - `Garamond-Italic.ttf`  

Either the original `EBGaramond-*` names or the `Garamond-*` names will work.

### Option B: Another Garamond (e.g. Adobe Garamond)

If you have other Garamond TTF/OTF files:

1. Place in this folder (`fonts/`) with one of these naming patterns:
   - `Garamond-Regular.ttf` / `Garamond-Bold.ttf` / `Garamond-Italic.ttf`  
   - or `EBGaramond-Regular.ttf` / `EBGaramond-Bold.ttf` / `EBGaramond-Italic.ttf`

2. The builder will use them automatically. If a file is missing, it falls back to Liberation Serif (Linux) or Helvetica (macOS/Windows).

### Custom font directory

To use a different folder (e.g. a global fonts directory), set in `.env`:

```env
FONTS_DIR=/path/to/your/fonts
```

That directory should contain the same filenames as above.
