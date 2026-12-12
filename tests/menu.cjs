const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const home = process.env.HOME;
const raw = fs.readFileSync(process.argv[2], 'utf8');
for (const file of ['/usr/share/omarchy/shell/plugins/menu/MenuModel.js',
                    path.join(home, '.config/omarchy/plugins/vetro.menu/MenuModel.js')]) {
  if (!fs.existsSync(file)) continue;
  const model = require(file);
  const rows = model.parseMenuJsonc(raw);
  const {items,itemOrder} = model.mergeMenuSources([], rows);
  const keys = itemOrder.filter(k => k.startsWith('toolbox.') && items[k].action);
  assert.ok(keys.length > 675);
  for (const key of keys) {
    const item = items[key];
    assert.ok(items[item.parent]);
    assert.ok(model.isVisible(items, itemOrder, {}, item));
    assert.match(item.action, /^omarchy-toolbox [a-z0-9-]+$/);
  }
  for (const query of ['resize image','photo editor','pdf merge','format json','pdf split']) {
    assert.ok(keys.some(id => model.matchesQuery(items[id],query,true)),query);
  }
  console.log(file, keys.length, 'visible actions');
}
