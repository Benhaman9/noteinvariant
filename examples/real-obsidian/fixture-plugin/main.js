'use strict';
const { Plugin, TFile } = require('obsidian');

module.exports = class NoteInvariantFixture extends Plugin {
  async migrateSyntheticNotes() {
    const vault = this.app.vault;
    const marker = vault.getAbstractFileByPath('SYNTHETIC.md');
    if (!(marker instanceof TFile) || (await vault.read(marker)) !== 'NoteInvariant disposable test fixture.\n') {
      throw new Error('Refusing to migrate outside the synthetic fixture.');
    }
    const legacy = vault.getAbstractFileByPath('Legacy.md');
    const obsolete = vault.getAbstractFileByPath('Obsolete.md');
    if (!(legacy instanceof TFile) || !(obsolete instanceof TFile)) throw new Error('Fixture files missing.');
    if (vault.getAbstractFileByPath('Migrated.md') || vault.getAbstractFileByPath('Migration log.md')) {
      throw new Error('Migration output already exists.');
    }
    await vault.rename(legacy, 'Migrated.md');
    await vault.modify(legacy, '# Migrated\n\nSynthetic payload retained.\n');
    await vault.create('Migration log.md', 'Migration completed.\n');
    await vault.delete(obsolete);
    return true;
  }
};
