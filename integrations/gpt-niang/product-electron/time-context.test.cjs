'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const { timeSlotOf, dayKindOf, holidayClauseOf, buildTimeContext } = require('./app/time-context.cjs');

test('timeSlotOf and dayKindOf cover all 9 time slots and weekdays/weekends in zh-CN and ja', () => {
  assert.equal(timeSlotOf(2, 'zh-CN'), '凌晨');
  assert.equal(timeSlotOf(5, 'zh-CN'), '清晨');
  assert.equal(timeSlotOf(8, 'zh-CN'), '早上');
  assert.equal(timeSlotOf(10, 'zh-CN'), '上午');
  assert.equal(timeSlotOf(12, 'zh-CN'), '中午');
  assert.equal(timeSlotOf(15, 'zh-CN'), '下午');
  assert.equal(timeSlotOf(18, 'zh-CN'), '傍晚');
  assert.equal(timeSlotOf(21, 'zh-CN'), '晚上');
  assert.equal(timeSlotOf(23, 'zh-CN'), '深夜');
  assert.equal(timeSlotOf(21, 'ja'), '夜');
  assert.equal(timeSlotOf(18, 'ja'), '夕方');

  assert.equal(dayKindOf(0, 'zh-CN'), '周末');
  assert.equal(dayKindOf(6, 'zh-CN'), '周末');
  assert.equal(dayKindOf(3, 'zh-CN'), '工作日');
  assert.equal(dayKindOf(0, 'ja'), '週末');
  assert.equal(dayKindOf(3, 'ja'), '平日');
});

test('holidayClauseOf resolves solar, lunar, lunarEve, and seasonal windows', () => {
  assert.equal(holidayClauseOf(new Date(2026, 0, 1), 'zh-CN'), '今天是新年第一天');
  assert.equal(holidayClauseOf(new Date(2026, 1, 14), 'zh-CN'), '今天是情人节');
  assert.equal(holidayClauseOf(new Date(2026, 1, 16), 'zh-CN'), '今天是除夕');
  assert.equal(holidayClauseOf(new Date(2026, 1, 17), 'zh-CN'), '今天是大年初一');
  assert.equal(holidayClauseOf(new Date(2026, 8, 25), 'zh-CN'), '今天是中秋节');
  assert.equal(holidayClauseOf(new Date(2026, 9, 1), 'zh-CN'), '今天是国庆节');
  assert.equal(holidayClauseOf(new Date(2026, 11, 25), 'zh-CN'), '今天是圣诞节');
  assert.equal(holidayClauseOf(new Date(2026, 11, 31), 'zh-CN'), '今天是跨年夜');
  assert.equal(holidayClauseOf(new Date(2026, 6, 15), 'zh-CN'), '正在放暑假');
  assert.equal(holidayClauseOf(new Date(2026, 11, 25), 'ja'), '今日はクリスマス');
});

test('buildTimeContext formats bilingual context and rejects invalid dates safely', () => {
  const zh = buildTimeContext(new Date(2026, 9, 8, 21, 32), 'zh-CN');
  assert(zh.includes('2026年10月8日星期四 21:32'));
  assert(zh.includes('晚上'));
  assert(zh.includes('工作日'));
  assert(zh.includes('国庆节刚过完'));

  const ja = buildTimeContext(new Date(2026, 9, 8, 21, 32), 'ja');
  assert(ja.includes('2026年10月8日 木曜日 21:32'));
  assert(ja.includes('夜'));
  assert(ja.includes('平日'));

  assert.equal(buildTimeContext(new Date('invalid'), 'zh-CN'), '');
  assert.equal(buildTimeContext(null, 'zh-CN'), '');
});
