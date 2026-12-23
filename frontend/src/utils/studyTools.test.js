import test from 'node:test'
import assert from 'node:assert/strict'
import { addDays, localDate, remaining, studyOrder, updateReminder } from './studyTools.js'

const anchor = new Date(2027, 2, 13, 19, 30).getTime()
const item = { id: 'test', repeat: 1, anchor, due: anchor, status: 'scheduled' }

test('snoozing a daily review keeps the original local time for the next day', () => {
  const snoozed = updateReminder([item], item.id, '10m', anchor)
  assert.equal(snoozed[0].due, anchor + 600000)
  const [done, next] = updateReminder(snoozed, item.id, 'completed', anchor + 600000)
  assert.equal(done.status, 'completed')
  assert.equal(localDate(next.due), '2027-03-14T19:30')
  assert.equal(next.status, 'scheduled')
  assert.notEqual(done.id, next.id)
})

test('overdue weekly reminders skip missed weeks and never duplicate history', () => {
  const now = addDays(anchor, 15)
  const rows = updateReminder([{ ...item, repeat: 7 }], 'test', 'skipped', now)
  assert.equal(rows[1].due, addDays(anchor, 21))
  assert.deepEqual(updateReminder(rows, 'test', 'completed', now), rows)
  assert.equal(updateReminder(rows, 'test', 'delete').length, 1)
})

test('pauses and finished sessions do not count extra time', () => {
  assert.equal(remaining({ minutes: 5, end: anchor + 300000 }, anchor + 60000), 240000)
  assert.equal(remaining({ minutes: 5, end: null, left: 240000 }, anchor + 700000), 240000)
  assert.equal(remaining({ minutes: 5, end: anchor + 300000 }, anchor + 700000), 0)
})

test('rank studied lessons by recall, including a zero score but excluding untouched levels', () => {
  const rows = studyOrder([{ levels: [
    { days_since_revision: 1, retention_estimate: 78 },
    { days_since_revision: null, retention_estimate: 50 },
    { days_since_revision: 0, retention_estimate: 0 },
  ] }])
  assert.deepEqual(rows.map(row => row.retention_estimate), [0, 78])
})