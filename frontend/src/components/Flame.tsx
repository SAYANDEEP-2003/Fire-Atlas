export type Mood = 'waving' | 'hello' | 'sleeping' | 'listening' | 'searching' | 'speaking' | 'sorry';

// The outline of the fire at three moments. All have the same number of points, so that one can melt into the next.
const OUTER = [
  'M80 140C52 140 36 121 36 98C36 74 54 64 60 46C63 36 60 26 50 18C74 18 92 33 98 52C102 47 103 41 101 34C114 46 124 71 124 97C124 121 108 140 80 140Z',
  'M80 140C52 140 38 121 37 99C35 78 50 67 55 50C58 39 55 30 44 24C69 20 90 32 97 50C102 45 105 38 105 30C117 45 125 73 124 98C123 121 108 140 80 140Z',
  'M80 140C52 140 35 120 36 96C38 73 57 61 64 43C68 32 66 22 58 12C80 18 96 35 99 55C102 50 102 45 98 38C112 49 123 70 124 95C125 120 108 140 80 140Z',
];
const INNER = [
  'M80 137C58 137 45 121 45 102C45 84 61 76 67 60C70 52 69 45 64 39C81 44 91 57 94 71C97 67 99 63 98 58C108 68 115 84 115 102C115 121 102 137 80 137Z',
  'M80 137C58 137 46 121 45 103C44 87 58 78 63 63C66 55 64 48 58 43C78 45 90 56 93 70C98 66 101 61 101 55C111 67 116 86 115 103C114 121 102 137 80 137Z',
  'M80 137C58 137 45 120 45 101C46 82 64 73 70 57C73 48 72 41 68 34C84 42 93 57 95 72C98 69 98 65 96 60C107 69 114 83 115 101C116 120 102 137 80 137Z',
];
const SPARK = 'M0 7C-4 7-6 4-6 1C-6-3-2-4-2-9C2-7 6-3 6 1C6 4 4 7 0 7Z';
const turns = (shapes: string[]) => [...shapes, shapes[0]].join(';');

/** A small flame that turns around the body. It is drawn twice, so that it can pass behind the body and in front of it. */
function Turning({ front, from, still }: { front: boolean; from: number; still: boolean }) {
  if (still) return front ? <path className="flame-spark" d={SPARK} transform={`translate(${from ? 140 : 22} ${from ? 60 : 72}) scale(.8)`} /> : null;
  const time = { dur: '7s', begin: `${-from * 7}s`, repeatCount: 'indefinite' };
  return <path className="flame-spark" d={SPARK}>
    <animateMotion path="M18 112A62 17 0 0 0 142 112A62 17 0 0 0 18 112" {...time} />
    <animate attributeName="opacity" calcMode="discrete" values={front ? '1;0' : '0;.7'} keyTimes="0;.5" {...time} />
  </path>;
}

/** The guide of a day's page: a flame that sits on a warm stone. Our own drawing, made of simple shapes. */
export default function Flame({ mood, still = false }: { mood: Mood; still?: boolean }) {
  const alive = (shapes: string[], dur: string) => still ? null : <animate attributeName="d" values={turns(shapes)} dur={dur} repeatCount="indefinite" calcMode="spline" keyTimes="0;.33;.66;1" keySplines=".4 0 .6 1;.4 0 .6 1;.4 0 .6 1" />;
  return <svg className={`flame is-${mood}${still ? ' is-still' : ''}`} viewBox="0 0 160 172" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="flame-light"><stop offset="0" stopColor="#ff8a3c" stopOpacity=".62" /><stop offset=".55" stopColor="#ff7a2c" stopOpacity=".2" /><stop offset="1" stopColor="#ff7a2c" stopOpacity="0" /></radialGradient>
      <linearGradient id="flame-outer" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#c9341a" /><stop offset=".5" stopColor="#ec5a24" /><stop offset="1" stopColor="#f98a2f" /></linearGradient>
      <radialGradient id="flame-inner" cx=".5" cy=".68" r=".66"><stop offset="0" stopColor="#ffe9ad" /><stop offset=".48" stopColor="#ffcf66" /><stop offset="1" stopColor="#ff9f3a" /></radialGradient>
      <radialGradient id="flame-screen"><stop offset="0" stopColor="#d6eeff" stopOpacity=".75" /><stop offset="1" stopColor="#d6eeff" stopOpacity="0" /></radialGradient>
    </defs>
    <circle className="flame-light" cx="80" cy="96" r="78" fill="url(#flame-light)" />
    <Turning front={false} from={0} still={still} /><Turning front={false} from={.5} still={still} />
    <path className="flame-stone" d="M33 146Q36 137 52 137L108 136Q124 136 128 146Q133 159 120 165L44 166Q27 160 33 146Z" /><path className="flame-crack" d="M48 150L60 146L68 153M96 158L106 151L117 154" />
    <g className="flame-body">
      <path d={OUTER[0]} fill="url(#flame-outer)">{alive(OUTER, '2.3s')}</path>
      <path d={INNER[0]} fill="url(#flame-inner)">{alive(INNER, '1.7s')}</path>
      <g className="flame-legs"><path d="M67 136Q61 143 62 151" /><path d="M93 136Q100 143 98 151" /><path className="flame-boot" d="M54 156Q54 150 62 150Q68 150 68 156Z" /><path className="flame-boot" d="M92 156Q92 150 98 150Q106 150 106 156Z" /></g>
      <path className="flame-scarf" d="M48 121Q80 137 112 121L114 128Q80 145 46 128Z" /><path className="flame-scarf" d="M102 128L114 141L102 143L96 131Z" />
      <g className="flame-face">
        <g className="flame-brows"><path d="M58 84Q64 80 70 83" /><path d="M90 83Q96 80 102 84" /></g>
        {mood === 'sleeping' ? <g className="flame-lids"><path d="M57 97Q64 103 71 97" /><path d="M89 97Q96 103 103 97" /></g>
          : <g className="flame-eyes"><ellipse cx="64" cy="97" rx="6.4" ry="8" /><ellipse cx="96" cy="97" rx="6.4" ry="8" /><circle className="flame-shine" cx="66.4" cy="93.6" r="2.3" /><circle className="flame-shine" cx="98.4" cy="93.6" r="2.3" /></g>}
        {mood === 'speaking' ? <g className="flame-mouth is-open"><ellipse cx="80" cy="111" rx="7.5" ry="6" /><ellipse className="flame-tongue" cx="80" cy="114.5" rx="4.5" ry="2.2" /></g>
          : mood === 'sleeping' ? <><ellipse className="flame-snore" cx="80" cy="111" rx="3.4" ry="2.8" /><circle className="flame-bubble" cx="90" cy="106" r="8" /></>
          : <path className="flame-smile" d={mood === 'sorry' ? 'M73 114Q80 108 87 114' : mood === 'searching' ? 'M75 111Q80 113 85 111' : 'M71 107Q80 118 89 107'} />}
      </g>
      {mood === 'searching' ? <g className="flame-typing">
        <path className="flame-arm" d="M44 112Q36 124 48 135" /><path className="flame-arm" d="M116 112Q124 124 112 135" />
        <ellipse className="flame-screenlight" cx="80" cy="110" rx="36" ry="18" fill="url(#flame-screen)" />
        <path className="flame-laptop" d="M55 119Q55 116 58 116L102 116Q105 116 105 119L108 141L52 141Z" /><path className="flame-laptop-base" d="M46 141L114 141L117 146L43 146Z" />
        <path className="flame-laptop-mark" d={SPARK} transform="translate(80 129) scale(.8)" />
        <circle className="flame-hand is-left" cx="50" cy="138" r="6" /><circle className="flame-hand is-right" cx="110" cy="138" r="6" />
      </g> : <>
        <g className="flame-rest"><path className="flame-arm" d="M42 110Q30 118 33 130" /><circle className="flame-hand" cx="34" cy="132" r="6.5" /></g>
        {mood === 'sleeping' || mood === 'sorry' ? <g className="flame-rest"><path className="flame-arm" d="M118 110Q130 118 127 130" /><circle className="flame-hand" cx="126" cy="132" r="6.5" /></g>
          : <g className="flame-wave"><path className="flame-arm" d="M117 110Q134 107 138 90" /><circle className="flame-hand" cx="139" cy="86" r="7.5" /><path className="flame-thumb" d="M133 86L128 82" /></g>}
      </>}
    </g>
    <Turning front from={0} still={still} /><Turning front from={.5} still={still} />
    {mood === 'sleeping' && <g className="flame-zzz"><text x="108" y="62">z</text><text x="120" y="44">z</text><text x="134" y="24">Z</text></g>}
  </svg>;
}
