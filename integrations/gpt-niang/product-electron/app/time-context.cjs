'use strict';

const SLOTS = [
  [23, '深夜', '深夜'],
  [19, '晚上', '夜'],
  [17, '傍晚', '夕方'],
  [13, '下午', '午後'],
  [11, '中午', '昼'],
  [9, '上午', '午前'],
  [7, '早上', '朝'],
  [5, '清晨', '早朝'],
  [0, '凌晨', '未明'],
];

const WEEKDAYS_ZH = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
const WEEKDAYS_JA = ['日曜日', '月曜日', '火曜日', '水曜日', '木曜日', '金曜日', '土曜日'];
const DAY_MS = 86_400_000;
const DEFAULT_AHEAD = 3;
const DEFAULT_SPAN = 1;
const DEFAULT_AFTER = 3;
const SEASON_AHEAD = 3;
const SEASON_ENDING_AHEAD = 3;
const SEASON_AFTER = 3;

function pad2(n) {
  return String(n).padStart(2, '0');
}

function isJa(lang) {
  return lang === 'ja';
}

function timeSlotOf(hour, lang = 'zh-CN') {
  const ja = isJa(lang);
  for (const [start, zhLabel, jaLabel] of SLOTS) {
    if (hour >= start) return ja ? jaLabel : zhLabel;
  }
  return ja ? '未明' : '凌晨';
}

function dayKindOf(day, lang = 'zh-CN') {
  const weekend = day === 0 || day === 6;
  if (isJa(lang)) return weekend ? '週末' : '平日';
  return weekend ? '周末' : '工作日';
}

const PRIORITY = [
  { kind: 'solar', key: '2-14', name: '情人节', jaName: 'バレンタインデー', after: 0 },
  { kind: 'solar', key: '12-31', name: '跨年夜', jaName: '大晦日', after: 0 },
  { kind: 'solar', key: '4-1', name: '愚人节', jaName: 'エイプリルフール', after: 0 },
  { kind: 'solar', key: '5-4', name: '青年节', jaName: '青年節', ahead: 0, after: 0 },

  { kind: 'lunarEve', name: '除夕', jaName: '旧暦の大晦日', ahead: 1, after: 0 },
  { kind: 'lunar', key: '1-15', name: '元宵节', jaName: '元宵節' },
  { kind: 'lunar', key: '1-1', name: '春节', jaName: '春節', spoken: '大年初一', jaSpoken: '旧正月元日', span: 15 },

  { kind: 'lunar', key: '8-15', name: '中秋节', jaName: '中秋節', span: 3, after: 2 },
  { kind: 'solar', key: '10-1', name: '国庆节', jaName: '国慶節', span: 7 },
  { kind: 'solar', key: '1-1', name: '元旦', jaName: '元旦', spoken: '新年第一天', jaSpoken: '元日', span: 3 },
  { kind: 'lunar', key: '5-5', name: '端午节', jaName: '端午節', span: 3 },
  { kind: 'solar', key: '4-4', name: '清明节', jaName: '清明節', span: 3, ahead: 1 },
  { kind: 'solar', key: '5-1', name: '劳动节', jaName: 'メーデー', span: 3 },
  { kind: 'solar', key: '6-1', name: '儿童节', jaName: 'こどもの日' },

  { kind: 'lunar', key: '7-7', name: '七夕', jaName: '七夕' },
  { kind: 'lunar', key: '7-15', name: '中元节', jaName: 'お盆（中元節）' },
  { kind: 'lunar', key: '2-2', name: '龙抬头', jaName: '龍抬頭' },
  { kind: 'lunar', key: '9-9', name: '重阳节', jaName: '重陽の節句' },
  { kind: 'lunar', key: '12-8', name: '腊八节', jaName: '臘八節' },
  { kind: 'lunar', key: '12-23', name: '小年', jaName: '小年' },

  { kind: 'season', from: '1-20', to: '2-18', name: '寒假', jaName: '冬休み' },
  { kind: 'season', from: '7-1', to: '8-29', name: '暑假', jaName: '夏休み' },

  { kind: 'solar', key: '3-8', name: '妇女节', jaName: '国際女性デー' },
  { kind: 'solar', key: '9-10', name: '教师节', jaName: '教師の日' },
  { kind: 'solar', key: '7-1', name: '建党节', jaName: '建党記念日' },
  { kind: 'solar', key: '8-1', name: '建军节', jaName: '建軍記念日' },
  { kind: 'solar', key: '10-31', name: '万圣夜', jaName: 'ハロウィン' },
  { kind: 'solar', key: '12-24', name: '平安夜', jaName: 'クリスマスイブ', after: 0 },
  { kind: 'solar', key: '12-25', name: '圣诞节', jaName: 'クリスマス' },
];

const SOLAR_INDEX = new Map();
const LUNAR_INDEX = new Map();
const SEASON_ENTRIES = [];
let LUNAR_EVE;

PRIORITY.forEach((entry, priority) => {
  if (entry.kind === 'solar') SOLAR_INDEX.set(entry.key, { entry, priority });
  else if (entry.kind === 'lunar') LUNAR_INDEX.set(entry.key, { entry, priority });
  else if (entry.kind === 'lunarEve') LUNAR_EVE = { entry, priority };
  else SEASON_ENTRIES.push({ entry, priority, from: entry.from, to: entry.to });
});

let lunarFormatter;

function getLunarFormatter() {
  if (lunarFormatter === null) return undefined;
  if (!lunarFormatter) {
    try {
      const fmt = new Intl.DateTimeFormat('en-u-ca-chinese', { month: 'numeric', day: 'numeric', year: 'numeric' });
      lunarFormatter = fmt.resolvedOptions().calendar === 'chinese' ? fmt : null;
    } catch {
      lunarFormatter = null;
    }
  }
  return lunarFormatter ?? undefined;
}

function dayOfYear(date) {
  return (Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - Date.UTC(date.getFullYear(), 0, 1)) / DAY_MS;
}

function dayOfYearOf(year, monthDay) {
  const [month, day] = monthDay.split('-').map(Number);
  return (Date.UTC(year, (month ?? 1) - 1, day ?? 1) - Date.UTC(year, 0, 1)) / DAY_MS;
}

function lunarPartsOf(date) {
  const fmt = getLunarFormatter();
  if (!fmt) return undefined;
  const parts = fmt.formatToParts(date);
  const pick = type => parts.find(p => p.type === type)?.value;
  const rawMonth = pick('month');
  const rawDay = pick('day');
  const rawYear = pick('relatedYear') ?? pick('year');
  if (!rawMonth || !rawDay || !rawYear) return undefined;
  const month = Number.parseInt(rawMonth, 10);
  const day = Number.parseInt(rawDay, 10);
  const year = Number.parseInt(rawYear, 10);
  if (!Number.isFinite(month) || !Number.isFinite(day) || !Number.isFinite(year)) return undefined;
  const gregorianYear = date.getFullYear();
  if (year !== gregorianYear && year !== gregorianYear - 1) return undefined;
  return { month: /bis/i.test(rawMonth) ? -month : month, day };
}

function isLunarEve(date) {
  const today = lunarPartsOf(date);
  if (!today || today.month !== 12) return false;
  const next = lunarPartsOf(new Date(date.getFullYear(), date.getMonth(), date.getDate() + 1));
  return Boolean(next && next.month === 1 && next.day === 1);
}

function entriesAt(date) {
  const out = [];
  const solar = SOLAR_INDEX.get(date.getMonth() + 1 + '-' + date.getDate());
  if (solar) out.push(solar);
  const lunar = lunarPartsOf(date);
  if (lunar && lunar.month > 0) {
    const hit = LUNAR_INDEX.get(lunar.month + '-' + lunar.day);
    if (hit) out.push(hit);
  }
  if (LUNAR_EVE && isLunarEve(date)) out.push(LUNAR_EVE);
  return out;
}

function phraseOf(entry, delta, lang) {
  const ja = isJa(lang);
  const span = entry.span ?? DEFAULT_SPAN;
  const name = ja ? (entry.jaName || entry.name) : entry.name;
  const spoken = ja ? (entry.jaSpoken || name) : (entry.spoken ?? entry.name);
  if (delta > 0) {
    if (ja) return delta === 1 ? `明日は${name}` : `もうすぐ${name}`;
    return delta === 1 ? '明天就是' + name : '快要过' + name + '了';
  }
  if (delta === 0) return ja ? `今日は${spoken}` : '今天是' + spoken;
  const daysIn = -delta;
  if (daysIn < span) {
    if (ja) return span - daysIn === 1 ? `${name}休みの最終日` : `${name}休み期間中`;
    return span - daysIn === 1 ? name + '假期最后一天了' : '还在' + name + '假期里';
  }
  const rest = daysIn - span;
  if (ja) return rest <= 1 ? `${name}が終わったばかり` : `${name}はあっという間に過ぎた`;
  return rest <= 1 ? name + '刚过完' : name + '这么快就过完了';
}

function candidateOf(ranked, delta, lang) {
  const { entry, priority } = ranked;
  const ahead = entry.ahead ?? DEFAULT_AHEAD;
  const span = entry.span ?? DEFAULT_SPAN;
  const after = entry.after ?? DEFAULT_AFTER;
  const daysIn = -delta;
  if (delta > 0) {
    if (delta > ahead) return undefined;
  } else if (delta < 0) {
    if (daysIn >= span + after) return undefined;
  }
  return { clause: phraseOf(entry, delta, lang), priority };
}

function seasonCandidateOf(date, lang) {
  const ja = isJa(lang);
  const year = date.getFullYear();
  const today = dayOfYear(date);
  for (const ranked of SEASON_ENTRIES) {
    const { entry, priority, from: fromMd, to: toMd } = ranked;
    const name = ja ? (entry.jaName || entry.name) : entry.name;
    const from = dayOfYearOf(year, fromMd);
    const to = dayOfYearOf(year, toMd);
    if (today < from) {
      const ahead = from - today;
      if (ahead > SEASON_AHEAD) continue;
      if (ja) return { clause: ahead === 1 ? `明日から${name}` : `もうすぐ${name}`, priority };
      return { clause: ahead === 1 ? '明天就放' + name + '了' : '快要放' + name + '了', priority };
    }
    if (today <= to) {
      if (today === from) return { clause: ja ? `${name}が始まった` : name + '开始了', priority };
      if (to - today < SEASON_ENDING_AHEAD) return { clause: ja ? `${name}はもうすぐ終わり` : name + '快结束了', priority };
      return { clause: ja ? `${name}の真っ最中` : '正在放' + name, priority };
    }
    const rest = today - to - 1;
    if (rest >= SEASON_AFTER) continue;
    if (ja) return { clause: rest <= 1 ? `${name}が終わったばかり` : `${name}はあっという間に終わった`, priority };
    return { clause: rest <= 1 ? name + '刚结束' : name + '这么快就过完了', priority };
  }
  return undefined;
}

const HOLIDAY_ENTRIES = PRIORITY.filter(e => e.kind !== 'season');
const MAX_AHEAD = Math.max(...HOLIDAY_ENTRIES.map(e => e.ahead ?? DEFAULT_AHEAD));
const MAX_LOOKBACK = Math.max(...HOLIDAY_ENTRIES.map(e => (e.span ?? DEFAULT_SPAN) - 1 + (e.after ?? DEFAULT_AFTER)));

function holidayClauseOf(date, lang = 'zh-CN') {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return '';
  let best;
  const keep = candidate => {
    if (candidate && (!best || candidate.priority < best.priority)) best = candidate;
  };
  for (let delta = -MAX_LOOKBACK; delta <= MAX_AHEAD; delta++) {
    const day = new Date(date.getFullYear(), date.getMonth(), date.getDate() + delta);
    for (const ranked of entriesAt(day)) keep(candidateOf(ranked, delta, lang));
  }
  keep(seasonCandidateOf(date, lang));
  return best ? best.clause : '';
}

function buildTimeContext(date = new Date(), lang = 'zh-CN') {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return '';
  const day = date.getDay();
  const hour = date.getHours();
  const holiday = holidayClauseOf(date, lang);
  if (isJa(lang)) {
    return (
      `【現在の背景】今は ${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日 ${WEEKDAYS_JA[day] ?? ''} ` +
      `${pad2(hour)}:${pad2(date.getMinutes())}（${timeSlotOf(hour, lang)}・${dayKindOf(day, lang)}` +
      `${holiday ? '・' + holiday : ''}）。これは背景情報であり、毎回わざわざ時刻や祝日を口にする必要はありません。自然な場面でだけ軽く触れてください。`
    );
  }
  return (
    `【当下】现在是${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日${WEEKDAYS_ZH[day] ?? '星期?'} ` +
    `${pad2(hour)}:${pad2(date.getMinutes())}，${timeSlotOf(hour, lang)}，${dayKindOf(day, lang)}` +
    `${holiday ? '，' + holiday : ''}。这只是背景，不必刻意报时，也别句句都提节日——多数时候正常说话就好，真贴切时才顺口带一句。`
  );
}

module.exports = { timeSlotOf, dayKindOf, holidayClauseOf, buildTimeContext };
