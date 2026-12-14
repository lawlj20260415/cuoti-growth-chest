/* 宠物小窝 2.0 — SVG 全身卡通萌宠形象库（奶龙式 Q 版全身造型）
 * 结构：大头(60%) + 圆滚滚身子 + 小短手 + 小短腿 + 圆脚，站立全身像。
 * 径向渐变立体上色 + 水汪汪高光大眼 + 腮红 + 地面柔影。
 * 全部内联 SVG，离线可用、任意缩放。
 */
(function () {
  const uid = (() => { let i = 0; return () => `pg${++i}`; })();

  // 盲盒级大眼睛：深色虹膜 + 彩色下虹膜 + 三重高光 + 顶部反光线
  function eyes(x1, x2, y, iris = '#3a3244', r = 12, accent = null) {
    const one = (cx) => {
      const acc = accent
        ? `<ellipse cx="${cx}" cy="${y + r * 0.32}" rx="${r * 0.72}" ry="${r * 0.5}" fill="${accent}" opacity=".85"/>`
        : '';
      return `
      <ellipse cx="${cx}" cy="${y}" rx="${r}" ry="${r * 1.12}" fill="${iris}"/>
      ${acc}
      <circle cx="${cx - r * 0.34}" cy="${y - r * 0.42}" r="${r * 0.34}" fill="#fff"/>
      <circle cx="${cx - r * 0.02}" cy="${y - r * 0.55}" r="${r * 0.14}" fill="#fff" opacity=".9"/>
      <circle cx="${cx + r * 0.28}" cy="${y + r * 0.3}" r="${r * 0.15}" fill="#fff" opacity=".8"/>`;
    };
    return one(x1) + one(x2);
  }
  const blush = (y) => `
    <ellipse cx="58" cy="${y}" rx="10" ry="6" fill="#ff9fb2" opacity=".55"/>
    <ellipse cx="142" cy="${y}" rx="10" ry="6" fill="#ff9fb2" opacity=".55"/>`;
  const smile = (y) => `<path d="M92 ${y} Q100 ${y + 8} 108 ${y}" stroke="#7a4a4a" stroke-width="3" fill="none" stroke-linecap="round"/>`;
  const openSmile = (y) => `
    <path d="M88 ${y} Q100 ${y + 16} 112 ${y} Q100 ${y + 6} 88 ${y}" fill="#8a4a4a"/>
    <ellipse cx="100" cy="${y + 11}" rx="7" ry="4.5" fill="#ff8da1"/>`;
  function grad(id, from, to, cy = .35) {
    return `<radialGradient id="${id}" cx=".5" cy="${cy}" r=".8">
      <stop offset="0" stop-color="${from}"/><stop offset="1" stop-color="${to}"/>
    </radialGradient>`;
  }
  const shadow = `<ellipse cx="100" cy="212" rx="46" ry="8" fill="#1a2a4a" opacity=".08"/>`;
  // 盲盒质感：头顶柔光 + 下巴投影（所有形象头部位置统一，可通用叠加）
  const blindboxLight = `
    <ellipse cx="74" cy="46" rx="26" ry="13" fill="#fff" opacity=".3" transform="rotate(-18 74 46)"/>
    <ellipse cx="100" cy="139" rx="38" ry="11" fill="#1a2a4a" opacity=".05"/>`;
  const wrap = (inner) => `<svg viewBox="0 0 200 224" xmlns="http://www.w3.org/2000/svg">${inner}${blindboxLight}</svg>`;

  // 全身通用骨架：legs → body → belly → arms → head → face
  function body_(g, legColor) {
    return `
      <ellipse cx="80" cy="194" rx="11" ry="13" fill="${legColor}"/>
      <ellipse cx="120" cy="194" rx="11" ry="13" fill="${legColor}"/>
      <ellipse cx="80" cy="203" rx="14" ry="7" fill="${legColor}"/>
      <ellipse cx="120" cy="203" rx="14" ry="7" fill="${legColor}"/>
      <ellipse cx="100" cy="154" rx="46" ry="40" fill="url(#${g})"/>`;
  }
  const belly_ = (g) => `<ellipse cx="100" cy="162" rx="27" ry="23" fill="url(#${g})"/>`;
  function arms_(g, rot = 14) {
    return `
      <ellipse cx="52" cy="150" rx="9" ry="15" fill="url(#${g})" transform="rotate(${-rot} 52 150)"/>
      <ellipse cx="148" cy="150" rx="9" ry="15" fill="url(#${g})" transform="rotate(${rot} 148 150)"/>`;
  }

  /* ---------------- 蛋 ---------------- */
  function egg() {
    const g = uid();
    return wrap(`
      <defs>${grad(g, '#ffffff', '#e8eef8', .3)}
        <radialGradient id="${g}g" cx=".5" cy=".45" r=".5">
          <stop offset="0" stop-color="#ffe9a8" stop-opacity=".9"/>
          <stop offset="1" stop-color="#ffe9a8" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <ellipse cx="100" cy="204" rx="44" ry="8" fill="#1a2a4a" opacity=".08"/>
      <circle cx="100" cy="92" r="46" fill="url(#${g}g)"/>
      <ellipse cx="100" cy="122" rx="52" ry="62" fill="url(#${g})"/>
      <ellipse cx="82" cy="96" rx="9" ry="6" fill="#bcd4f5" opacity=".7"/>
      <ellipse cx="118" cy="158" rx="7" ry="5" fill="#bcd4f5" opacity=".6"/>
      <ellipse cx="126" cy="106" rx="5" ry="4" fill="#cfe0fa" opacity=".7"/>
      <path d="M78 76 L88 66 L96 74 L106 64 L116 72 L124 66" fill="none" stroke="#d9b25c" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
      ${eyes(86, 114, 118, '#3a3244', 10, '#f5b942')}
      ${blush(136)}
      ${smile(140)}`);
  }

  /* ---------------- 小猫（奶白） ---------------- */
  function cat() {
    const g = uid(), b = uid(), m = uid();
    return wrap(`
      <defs>${grad(g, '#fdf3e0', '#f0dab5')}${grad(b, '#ff8585', '#dd4f4f', .4)}${grad(m, '#fffbf2', '#f4e6c8', .5)}</defs>
      ${shadow}
      <path d="M142 158 Q178 150 170 112" fill="none" stroke="#ecd6b2" stroke-width="13" stroke-linecap="round"/>
      ${body_(g, '#f0dab5')}
      ${belly_(m)}
      ${arms_(g)}
      <path d="M60 40 L76 8 L98 36 Z" fill="#f5e6cc"/>
      <path d="M140 40 L124 8 L102 36 Z" fill="#f5e6cc"/>
      <path d="M68 34 L76 16 L85 32 Z" fill="#ffc9d6"/>
      <path d="M132 34 L124 16 L115 32 Z" fill="#ffc9d6"/>
      <ellipse cx="100" cy="80" rx="58" ry="52" fill="url(#${g})"/>
      <path d="M70 52 Q77 45 84 51" stroke="#dfc096" stroke-width="4" fill="none" stroke-linecap="round"/>
      <path d="M116 51 Q123 45 130 52" stroke="#dfc096" stroke-width="4" fill="none" stroke-linecap="round"/>
      ${eyes(78, 122, 74, '#3a3244', 12, '#f5b942')}
      <path d="M92 96 L96 103 M108 96 L104 103" stroke="#8a5a5a" stroke-width="2.5" stroke-linecap="round"/>
      ${blush(94)}
      ${openSmile(102)}
      <path d="M60 88 L46 83 M60 97 L45 97 M140 88 L154 83 M140 97 L155 97" stroke="#c8a077" stroke-width="2.5" stroke-linecap="round"/>
      <circle cx="100" cy="140" r="12" fill="url(#${b})"/>
      <circle cx="100" cy="144" r="4.5" fill="#ffd76e"/>`);
  }

  /* ---------------- 柯基犬 ---------------- */
  function dog() {
    const g = uid(), m = uid();
    return wrap(`
      <defs>${grad(g, '#ffcf9e', '#f3a05c')}${grad(m, '#fff6ea', '#f7e9d2', .5)}</defs>
      ${shadow}
      ${body_(g, '#f3a05c')}
      ${belly_(m)}
      ${arms_(g)}
      <ellipse cx="100" cy="80" rx="58" ry="52" fill="url(#${g})"/>
      <ellipse cx="58" cy="86" rx="16" ry="26" fill="#e8924a" transform="rotate(12 58 86)"/>
      <ellipse cx="142" cy="86" rx="16" ry="26" fill="#e8924a" transform="rotate(-12 142 86)"/>
      <ellipse cx="100" cy="102" rx="30" ry="22" fill="url(#${m})"/>
      ${eyes(78, 122, 72, '#3a3244', 12, '#8a5a3a')}
      <ellipse cx="100" cy="94" rx="8" ry="6" fill="#4a3a35"/>
      ${openSmile(102)}
      ${blush(92)}`);
  }

  /* ---------------- 小兔 ---------------- */
  function rabbit() {
    const g = uid(), p = uid();
    return wrap(`
      <defs>${grad(g, '#fefefe', '#dfe3ee')}${grad(p, '#ffd9e2', '#ffc0cf', .4)}</defs>
      ${shadow}
      <circle cx="152" cy="164" r="12" fill="#eceef5" stroke="#cfd5e4" stroke-width="2"/>
      ${body_(g, '#d5dae8')}
      <ellipse cx="100" cy="154" rx="46" ry="40" fill="url(#${g})" stroke="#c9cfdf" stroke-width="2"/>
      ${belly_(p)}
      <ellipse cx="52" cy="150" rx="9" ry="15" fill="url(#${g})" stroke="#c9cfdf" stroke-width="2" transform="rotate(-10 52 150)"/>
      <ellipse cx="148" cy="150" rx="9" ry="15" fill="url(#${g})" stroke="#c9cfdf" stroke-width="2" transform="rotate(10 148 150)"/>
      <ellipse cx="72" cy="34" rx="14" ry="34" fill="url(#${g})" stroke="#c9cfdf" stroke-width="2" transform="rotate(-10 72 34)"/>
      <ellipse cx="128" cy="34" rx="14" ry="34" fill="url(#${g})" stroke="#c9cfdf" stroke-width="2" transform="rotate(10 128 34)"/>
      <ellipse cx="73" cy="38" rx="6" ry="24" fill="url(#${p})" transform="rotate(-10 73 38)"/>
      <ellipse cx="127" cy="38" rx="6" ry="24" fill="url(#${p})" transform="rotate(10 127 38)"/>
      <ellipse cx="100" cy="80" rx="56" ry="50" fill="url(#${g})" stroke="#c9cfdf" stroke-width="2"/>
      ${eyes(80, 120, 74, '#4a3f52', 11, '#e88aa0')}
      <path d="M96 90 L100 96 L104 90" stroke="#8a5a5a" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      ${smile(100)}
      ${blush(92)}`);
  }

  /* ---------------- 小熊 ---------------- */
  function bear() {
    const g = uid(), m = uid();
    return wrap(`
      <defs>${grad(g, '#dca86c', '#b9834d')}${grad(m, '#f4e0c3', '#e6cd9d', .5)}</defs>
      ${shadow}
      ${body_(g, '#b9834d')}
      ${belly_(m)}
      ${arms_(g)}
      <circle cx="58" cy="42" r="19" fill="url(#${g})"/>
      <circle cx="142" cy="42" r="19" fill="url(#${g})"/>
      <circle cx="58" cy="42" r="8.5" fill="#e6cd9d"/>
      <circle cx="142" cy="42" r="8.5" fill="#e6cd9d"/>
      <ellipse cx="100" cy="80" rx="58" ry="52" fill="url(#${g})"/>
      <ellipse cx="100" cy="100" rx="30" ry="22" fill="url(#${m})"/>
      ${eyes(78, 122, 72, '#3d3229', 12, '#c98a3e')}
      <ellipse cx="100" cy="94" rx="8.5" ry="6.5" fill="#5a4636"/>
      ${smile(104)}
      ${blush(92)}`);
  }

  /* ---------------- 熊猫 ---------------- */
  function panda() {
    const g = uid(), d = uid(), bl = uid();
    return wrap(`
      <defs>${grad(g, '#ffffff', '#e7ebf2')}${grad(bl, '#f4f6fa', '#e4e8f0', .5)}
        <radialGradient id="${d}" cx=".5" cy=".4" r=".7">
          <stop offset="0" stop-color="#4a4a52"/><stop offset="1" stop-color="#232329"/>
        </radialGradient>
      </defs>
      ${shadow}
      ${body_(g, '#2e2e36')}
      <ellipse cx="80" cy="203" rx="14" ry="7" fill="#44444e"/>
      <ellipse cx="120" cy="203" rx="14" ry="7" fill="#44444e"/>
      ${belly_(bl)}
      <ellipse cx="52" cy="150" rx="10" ry="16" fill="url(#${d})" transform="rotate(-14 52 150)"/>
      <ellipse cx="148" cy="150" rx="10" ry="16" fill="url(#${d})" transform="rotate(14 148 150)"/>
      <circle cx="60" cy="36" r="19" fill="url(#${d})"/>
      <circle cx="140" cy="36" r="19" fill="url(#${d})"/>
      <ellipse cx="100" cy="80" rx="58" ry="52" fill="url(#${g})"/>
      <ellipse cx="77" cy="72" rx="17" ry="20" fill="url(#${d})" transform="rotate(-14 77 72)"/>
      <ellipse cx="123" cy="72" rx="17" ry="20" fill="url(#${d})" transform="rotate(14 123 72)"/>
      <circle cx="79" cy="73" r="8.5" fill="#232329"/>
      <ellipse cx="79" cy="76" rx="5.5" ry="3.6" fill="#6f8fd0" opacity=".85"/>
      <circle cx="77" cy="70" r="3.2" fill="#fff"/>
      <circle cx="121" cy="73" r="8.5" fill="#232329"/>
      <ellipse cx="121" cy="76" rx="5.5" ry="3.6" fill="#6f8fd0" opacity=".85"/>
      <circle cx="119" cy="70" r="3.2" fill="#fff"/>
      <ellipse cx="100" cy="94" rx="8" ry="6" fill="#3d3d46"/>
      ${smile(102)}
      ${blush(100)}`);
  }

  /* ---------------- 小狐 ---------------- */
  function fox() {
    const g = uid(), m = uid();
    return wrap(`
      <defs>${grad(g, '#ffb984', '#ef8a49')}${grad(m, '#fff3e4', '#ffe8cd', .5)}</defs>
      ${shadow}
      <ellipse cx="150" cy="164" rx="32" ry="20" fill="url(#${g})" transform="rotate(30 150 164)"/>
      <ellipse cx="168" cy="176" rx="13" ry="9" fill="#fff6ea" transform="rotate(30 168 176)"/>
      ${body_(g, '#ef8a49')}
      ${belly_(m)}
      ${arms_(g)}
      <path d="M58 44 L64 4 L96 32 Z" fill="url(#${g})"/>
      <path d="M142 44 L136 4 L104 32 Z" fill="url(#${g})"/>
      <path d="M62 34 L66 14 L80 28 Z" fill="#5a4436"/>
      <path d="M138 34 L134 14 L120 28 Z" fill="#5a4436"/>
      <ellipse cx="100" cy="80" rx="57" ry="51" fill="url(#${g})"/>
      <ellipse cx="100" cy="102" rx="30" ry="21" fill="url(#${m})"/>
      ${eyes(78, 122, 72, '#5a4430', 11, '#e8a03e')}
      <ellipse cx="100" cy="94" rx="7.5" ry="5.5" fill="#5a4436"/>
      ${openSmile(102)}
      ${blush(90)}`);
  }

  /* ---------------- 企鹅 ---------------- */
  function penguin() {
    const g = uid(), b = uid();
    return wrap(`
      <defs>${grad(g, '#7fa8d9', '#446d9c')}${grad(b, '#ffffff', '#e9eef7', .45)}</defs>
      ${shadow}
      ${body_(g, '#ffb14d')}
      ${belly_(b)}
      <ellipse cx="54" cy="146" rx="10" ry="18" fill="url(#${g})" transform="rotate(20 54 146)"/>
      <ellipse cx="146" cy="146" rx="10" ry="18" fill="url(#${g})" transform="rotate(-20 146 146)"/>
      <ellipse cx="100" cy="80" rx="56" ry="50" fill="url(#${g})"/>
      <ellipse cx="100" cy="92" rx="40" ry="36" fill="url(#${b})"/>
      <path d="M86 44 Q100 32 114 44" stroke="#35547e" stroke-width="5" fill="none" stroke-linecap="round"/>
      ${eyes(80, 120, 70, '#26303e', 11, '#5a9ad0')}
      <path d="M90 84 Q100 98 110 84 Q100 90 90 84" fill="#ffb14d"/>
      ${blush(88)}`);
  }

  /* ---------------- 小恐龙 ---------------- */
  function dino() {
    const g = uid(), b = uid();
    return wrap(`
      <defs>${grad(g, '#a8dfc0', '#64b689')}${grad(b, '#eafff2', '#d0f1de', .5)}</defs>
      ${shadow}
      <ellipse cx="152" cy="168" rx="26" ry="15" fill="url(#${g})" transform="rotate(32 152 168)"/>
      ${body_(g, '#64b689')}
      ${belly_(b)}
      ${arms_(g)}
      <path d="M64 44 L70 22 L80 40 Z" fill="#3f9868"/>
      <path d="M90 34 L98 14 L106 34 Z" fill="#3f9868"/>
      <path d="M118 40 L126 22 L132 44 Z" fill="#3f9868"/>
      <ellipse cx="100" cy="80" rx="58" ry="52" fill="url(#${g})"/>
      ${eyes(78, 122, 74, '#2e4436', 12, '#5ac08a')}
      ${openSmile(100)}
      ${blush(92)}
      <circle cx="86" cy="52" r="3" fill="#3f9868"/>
      <circle cx="100" cy="48" r="3" fill="#3f9868"/>
      <circle cx="114" cy="52" r="3" fill="#3f9868"/>`);
  }

  window.PET_ART = {
    egg: egg, cat: cat, dog: dog, rabbit: rabbit,
    bear: bear, panda: panda, fox: fox, penguin: penguin, dino: dino,
  };
})();
