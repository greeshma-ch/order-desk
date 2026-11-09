# Order Desk Frontend Design System

Extracted from `GeminiPrototype.tsx.tsx` for reference during implementation.

## Color Palette

### Brand Colors (Orange/Amber)
- **Primary 500**: `#EA580C` (orange-600) - Main CTAs, active states
- **Primary 600**: `#C2410C` (orange-700) - Hover states
- **Primary 100**: `#FFF7ED` (orange-50) - Light backgrounds
- **Primary 900**: `#7C2D12` (orange-900) - Dark text on primary

### Surface Colors (Warm Neutral/Stone)
- **Background**: `#FAF6F0` (stone-50) - Main page background
- **Surface**: `#FFFFFF` (white) - Cards, panels
- **Surface Elevated**: `#F7F2EB` (stone-100) - Hover states, secondary surfaces
- **Border**: `#E6DDD3` (stone-200) - Default borders
- **Border Strong**: `#D8CBBF` (stone-300) - Input borders, stronger dividers

### Semantic Colors
- **Success/Emerald**: `#10B981` (emerald-500) - Confirmed, sent states
- **Success Light**: `#E7F8EE` (emerald-50) - Success backgrounds
- **Success Dark**: `#065F46` (emerald-900) - Success text
- **Warning/Amber**: `#F59E0B` (amber-500) - Pending, awaiting states
- **Warning Light**: `#FFFBEB` (amber-50) - Warning backgrounds
- **Error/Rose**: `#EF4444` (rose-500) - Error, rejected states
- **Info/Sky**: `#0EA5E9` (sky-500) - Info, call channel

### Language Tag Colors
- **Hinglish**: Amber (`bg-amber-100 text-amber-900 border-amber-300`, dot: `bg-amber-500`)
- **Benglish**: Orange (`bg-orange-100 text-orange-900 border-orange-300`, dot: `bg-orange-600`)
- **Hindi**: Rose (`bg-rose-100 text-rose-900 border-rose-300`, dot: `bg-rose-500`)
- **Bengali**: Emerald (`bg-emerald-100 text-emerald-900 border-emerald-300`, dot: `bg-emerald-600`)
- **English**: Sky (`bg-sky-100 text-sky-900 border-sky-300`, dot: `bg-sky-600`)

### Channel Badge Colors
- **WhatsApp Voice**: Emerald (`bg-emerald-50 text-emerald-800 border-emerald-200`)
- **Phone Call**: Blue (`bg-blue-50 text-blue-800 border-blue-200`)
- **WhatsApp Text**: Teal (`bg-teal-50 text-teal-800 border-teal-200`)

### Status Badge Colors
- **Pending/Needs Voice**: Orange (`bg-orange-50 text-orange-700 border-orange-200`)
- **Confirmed/Sent**: Emerald (`bg-emerald-50 text-emerald-700 border-emerald-200`)

### Sidebar (Dark)
- **Background**: `#1A1412` (near black warm)
- **Surface**: `#261E1B` (dark card)
- **Border**: `#332924` (dark border)
- **Text Primary**: `#F5EFE6` (warm white)
- **Text Muted**: `#A89B91` (warm gray)
- **Accent**: `#EA580C` (orange)

## Typography

### Font Families
- **Sans (UI)**: `Noto Sans` (weights 400, 600) - Latin, general UI
- **Devanagari**: `Noto Sans Devanagari` (weights 400, 600) - Hindi, Marathi
- **Bengali**: `Noto Sans Bengali` (weights 400, 600) - Bengali
- **Display**: `Instrument Sans` (weights 400, 600) - Headlines, numbers

### Type Scale
- **Display XL**: `text-3xl font-bold` (30px) - Page titles
- **Display LG**: `text-2xl font-bold` (24px) - Section headers
- **Display MD**: `text-xl font-bold` (20px) - Card titles
- **Heading SM**: `text-lg font-bold` (18px) - Subsection headers
- **Body LG**: `text-base font-medium` (16px) - Important body text
- **Body**: `text-sm font-medium` (14px) - Default body
- **Body SM**: `text-sm` (14px) - Secondary text
- **Caption**: `text-xs font-medium` (12px) - Labels, metadata
- **Caption SM**: `text-[11px] font-medium` (11px) - Dense metadata
- **Micro**: `text-[10px] font-semibold` (10px) - Tags, badges, timestamps

### Font Weights
- **Normal**: 400
- **Medium**: 500 (via font-medium)
- **Semibold**: 600 (via font-semibold)
- **Bold**: 700 (via font-bold)

## Spacing System

Based on Tailwind's default scale (4px base unit):

- **Space 1**: 4px (`p-1`, `gap-1`, `m-1`)
- **Space 2**: 8px (`p-2`, `gap-2`, `m-2`) - Default component padding
- **Space 3**: 12px (`p-3`, `gap-3`)
- **Space 4**: 16px (`p-4`, `gap-4`, `m-4`) - Section padding
- **Space 5**: 20px (`p-5`, `gap-5`)
- **Space 6**: 24px (`p-6`, `gap-6`, `m-6`) - Page/container padding
- **Space 8**: 32px (`p-8`, `gap-8`) - Large section gaps
- **Space 10**: 40px (`p-10`)
- **Space 12**: 48px (`p-12`)

## Border Radius
- **SM**: `rounded` (4px) - Small elements, badges
- **MD**: `rounded-lg` (8px) - Inputs, buttons, cards
- **LG**: `rounded-xl` (12px) - Large cards, modals
- **XL**: `rounded-2xl` (16px) - Major panels, drawers
- **Full**: `rounded-full` - Pills, avatars, progress rings

## Shadows
- **XS**: `shadow-xs` (0 1px 2px) - Subtle depth
- **SM**: `shadow-sm` (0 1px 3px) - Cards, dropdowns
- **MD**: `shadow-md` (0 4px 6px) - Modals, drawers
- **LG**: `shadow-lg` (0 10px 15px) - Prominent overlays
- **XL**: `shadow-xl` (0 20px 25px) - Full-screen modals
- **Colored**: `shadow-orange-950/40`, `shadow-emerald-900/20` - Brand shadows

## Component Inventory

### Layout Components
1. **Sidebar** - Fixed left navigation (288px / lg:w-72), dark theme
2. **Top Bar** - Sticky header with title, language chips, actions
3. **Page Container** - Flex layout with sidebar + main content
4. **Modal/Drawer** - Overlay with backdrop blur, animated entry

### Navigation
1. **Nav Item** - Radio-style selection with badge count
2. **View Switcher** - Console vs Architecture tabs
3. **Language Pills** - 5 language chips in top bar

### Owner Panel Components
1. **Kanban Board** - 4 columns, vertical scroll per column
2. **Kanban Column** - Header with title/count, vertical card stack
3. **Order Card** - Compact preview: ID, language tag, customer, channel, status, total
4. **Order Detail Panel** - Full order view with audio, transcript, items, actions
5. **Audio Waveform Player** - Play/pause, animated bars, progress
6. **Transcript Box** - Dual: verbatim (native script) + English gloss
7. **Items Table** - SKU, modifier, qty (+/-), line total, grand total
8. **Voice Command Studio** - Push-to-talk mic, timer, language selector
9. **Voice Templates** - 1-tap preset buttons with wand icon
10. **Owner Transcript Editor** - Textarea with re-translate button
11. **Customer Reply Preview** - WhatsApp bubble with TTS player, text, UPI (removed)
12. **Action Buttons** - Send confirmation (primary), other actions

### Customer Tracker Components
1. **Status Timeline** - Vertical steps with icons, connectors
2. **ETA Ring** - Circular progress with countdown
3. **Voice Message Card** - Playable audio + caption
4. **Language Chips** - 5-language selector
4. **Hold-to-Talk** - Waveform recording interface
5. **Reorder Button** - Quick reorder action

### Shared/UI Components
1. **Language Badge** - Colored pill with dot indicator
2. **Channel Badge** - Icon + label, colored by channel
3. **Status Badge** - Colored pill with icon (pulse for pending)
4. **Phone Mask** - Utility: `+91 98XXX XX210` format
5. **Waveform Bars** - Animated vertical bars for audio
6. **Toast/Banner** - Fixed bottom-right, auto-dismiss
7. **Button Variants** - Primary (orange gradient), Secondary, Ghost, Danger
8. **Input/Textarea** - Consistent styling, focus states
9. **Select** - Styled dropdown
10. **Table** - Striped, hover, sticky header/footer

### Architecture View Components (Reference Only)
1. **Pipeline Stage Cards** - 5 stages, clickable deep-dive
2. **Code Blocks** - Dark theme, syntax highlighting colors
3. **Menu Catalog Cards** - SKU, price, aliases, add-alias input

## Layout Patterns

### Owner Panel (Tablet-First)
- **Sidebar**: Fixed 288px, full height
- **Main**: Flex-1, grid `xl:grid-cols-12`
  - **Queue**: `xl:col-span-4` - Order list with filters
  - **Detail**: `xl:col-span-8` - Audio + transcript + items + voice studio (2-col: 6+6)
- **Breakpoints**: Single column on mobile, 2-col on tablet, 12-col on desktop

### Customer Tracker (Mobile-First)
- **Single column**, full width
- **Status timeline** at top
- **ETA ring** prominent
- **Voice messages** list
- **Language chips** sticky or top
- **Hold-to-talk** at bottom

### Modal/Drawer
- **Centered** on desktop, **bottom sheet** on mobile
- **Backdrop**: `bg-black/60 backdrop-blur-xs`
- **Animation**: `animate-in fade-in zoom-in-95 duration-150`
- **Max width**: `max-w-2xl` (672px)

## Motion & Animation

### Transitions
- **Fast**: `duration-150` - Hover, focus
- **Normal**: `duration-200` - Panel expand, modal
- **Slow**: `duration-300` - Page transitions

### Key Animations
- **Waveform bars**: `transition-all duration-150` height change
- **Mic button**: `hover:scale-105`, recording `animate-pulse scale-105`
- **Toast**: `animate-bounce` entry
- **Modal**: `fade-in zoom-in-95`
- **Pulse indicator**: `animate-ping` for live status

### Reduced Motion
- Respect `prefers-reduced-motion: reduce`
- Disable: `animate-pulse`, `animate-ping`, `animate-spin`, `animate-bounce`
- Keep: `transition-colors`, `transition-opacity` (instant)

## Accessibility

### Contrast (WCAG AA)
- **Text on light**: Minimum 4.5:1 (stone-900 on stone-50 = 12.6:1 ✓)
- **Text on dark**: Minimum 4.5:1 (warm white on near-black = 15.3:1 ✓)
- **Interactive elements**: 3:1 for borders, focus rings
- **Focus rings**: `focus:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2`

### Touch Targets
- Minimum 44x44px (achieved via `py-3 px-4` / `h-12` minimums)
- Icon buttons: `w-10 h-10` minimum

### Screen Readers
- Semantic HTML: `<nav>`, `<main>`, `<section>`, `<article>`
- ARIA labels on icon-only buttons
- Live regions for toasts/status changes
- `lang` attribute on transcript sections

## Dark Mode
- Not required for this project (light only per SPEC)
- Sidebar uses dark theme intentionally

## Icons
- **Library**: `lucide-react`
- **Size**: `w-4 h-4` (16px) default, `w-5 h-5` (20px) large
- **Stroke width**: 2 (default)

## Breakpoints
- **Mobile**: `< 640px` (sm)
- **Tablet**: `640px - 1024px` (md-lg)
- **Desktop**: `1024px - 1280px` (xl)
- **Wide**: `> 1280px` (2xl)

## Z-Index Scale
- **Base**: 0-10
- **Sticky header**: 20
- **Dropdowns**: 30
- **Modals/Overlays**: 40-50
- **Toasts**: 50
- **Tooltips**: 60

## Implementation Notes

### Fonts (via @fontsource)
```bash
npm install @fontsource/noto-sans @fontsource/noto-sans-devanagari @fontsource/noto-sans-bengali @fontsource/instrument-sans
```
Import in `main.tsx`:
```ts
import '@fontsource/noto-sans/400.css';
import '@fontsource/noto-sans/600.css';
import '@fontsource/noto-sans-devanagari/400.css';
import '@fontsource/noto-sans-devanagari/600.css';
import '@fontsource/noto-sans-bengali/400.css';
import '@fontsource/noto-sans-bengali/600.css';
import '@fontsource/instrument-sans/400.css';
import '@fontsource/instrument-sans/600.css';
```

### Tailwind Font Config
```js
fontFamily: {
  sans: ['Noto Sans', 'system-ui', 'sans-serif'],
  devanagari: ['Noto Sans Devanagari', 'Noto Sans', 'system-ui', 'sans-serif'],
  bengali: ['Noto Sans Bengali', 'Noto Sans', 'system-ui', 'sans-serif'],
  display: ['Instrument Sans', 'Noto Sans', 'system-ui', 'sans-serif'],
}
```

### Language-Aware Font Application
```tsx
const fontClass = lang === 'Hindi' ? 'font-devanagari' : 
                  lang === 'Bengali' ? 'font-bengali' : 
                  'font-sans';
```

## Honesty Rules (Enforced)
- ❌ No "IndicWhisper" → ✅ "Gnani Prisma v3.0 (STT)"
- ❌ No "Sarvam Bulbul" → ✅ "Gnani Timbre (TTS)"
- ❌ No latency numbers (1.18s, 420ms, etc.)
- ❌ No confidence percentages (98.4%, etc.)
- ❌ No "AI cloned voice" → ✅ Static "Gnani Timbre (TTS)" label
- ❌ No "WhatsApp + IVR Live" → ✅ "Simulator"
- ❌ No UPI payment links/text
- ❌ No "auto-translated" claims
- ❌ No full phone numbers → ✅ Masked: `+91 98XXX XX210`
- ✅ Label simulated calls as "simulated"