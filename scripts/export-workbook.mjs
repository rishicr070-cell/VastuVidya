import fs from 'node:fs/promises'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = fileURLToPath(new URL('..', import.meta.url))
const resolveFrom = process.env.VASTU_ARTIFACT_NODE_MODULES
  ? path.join(process.env.VASTU_ARTIFACT_NODE_MODULES, 'workbook-entry.cjs')
  : fileURLToPath(import.meta.url)
const require = createRequire(resolveFrom)
const {SpreadsheetFile, Workbook} = await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href)
const dataset = JSON.parse(await fs.readFile(path.join(root,'data','seed.json'),'utf8'))
const title = name => name.split('_').map(word => word.charAt(0).toUpperCase()+word.slice(1)).join('_')
const book = Workbook.create()
const contents = book.worksheets.add('Catalogue_Index')
contents.showGridLines = false
const heading = contents.getRange('A1:C1')
heading.merge()
heading.values = [['VastuVidya — Water Heritage Catalogue']]
heading.format = {fill:'#31452E',font:{name:'Aptos',size:16,bold:true,color:'#FFFFFF'},rowHeight:28,verticalAlignment:'center'}
contents.getRange('A2:C2').merge()
contents.getRange('A2').values = [['A catalogue export with one worksheet per database relation.']]
contents.getRange('A3:C3').merge()
contents.getRange('A3').values = [['Negative years are BCE. Empty cells represent unknown or inapplicable fields.']]
contents.getRange('A5:C5').values = [['Worksheet','Records','Contents']]
contents.getRange('A5:C5').format = {fill:'#E6EDD9',font:{name:'Aptos',bold:true,color:'#31452E'},rowHeight:20}
const summaries = {
  publication:'Published sources and their URLs',
  structure_evidence:'Cited or reviewable observations linked to a structure',
  site_evidence:'Observations that apply to the site rather than a named structure',
  structure_reference:'Thematic associations with reference texts',
  inscription_record:'Inscriptions, link scope, and verification state',
  water_structure:'The physical works and their restoration links',
}
const entries = Object.entries(dataset)
const listing = entries.map(([table, rows])=>[title(table),rows.length,summaries[table] || table.replaceAll('_',' ')])
contents.getRangeByIndexes(5,0,listing.length,3).values = listing
contents.getRange('A6:C26').format.font = {name:'Aptos',size:11}
contents.getRange('A6:C26').format.rowHeight = 16
contents.getRange('A:A').format.columnWidth = 31
contents.getRange('B:B').format.columnWidth = 11
contents.getRange('C:C').format.columnWidth = 76
contents.getRange('A26:C26').values = [['Total catalogue records',entries.reduce((sum,[,records])=>sum+records.length,0),'Operational tables are excluded.']]
contents.getRange('A26:C26').format.fill = '#E6EDD9'
contents.getRange('A26:C26').format.font = {name:'Aptos',bold:true}
contents.freezePanes.freezeRows(5)

const wideColumns = new Set(['description','summary','observation','url','relevance_note'])
for (const [table,rows] of entries) {
  const sheet = book.worksheets.add(title(table))
  sheet.showGridLines = false
  sheet.tabColor = table.includes('evidence') || table === 'publication' ? '#6F8557' : '#C9D4BC'
  const keys = Object.keys(rows[0])
  const matrix = [keys, ...rows.map(row=>keys.map(key=>row[key] ?? null))]
  const range = sheet.getRangeByIndexes(0,0,matrix.length,keys.length)
  range.values = matrix
  range.format.font = {name:'Aptos',size:11,color:'#283329'}
  range.format.rowHeight = 18
  const header = sheet.getRangeByIndexes(0,0,1,keys.length)
  header.format = {fill:'#31452E',font:{name:'Aptos',size:11,bold:true,color:'#FFFFFF'},rowHeight:24,verticalAlignment:'center'}
  sheet.freezePanes.freezeRows(1)
  for (const [index,key] of keys.entries()) {
    const column = sheet.getRangeByIndexes(0,index,matrix.length,1)
    const width = wideColumns.has(key) ? 66 : key.endsWith('_id') || key.endsWith('_year') ? 18 :
      Math.min(46,Math.max(16,key.length+4,...rows.map(row=>String(row[key] ?? '').length + 2)))
    column.format.columnWidth = width
    if (wideColumns.has(key)) sheet.getRangeByIndexes(1,index,rows.length,1).format.wrapText = true
  }
  if (keys.some(key=>wideColumns.has(key))) {
    rows.forEach((row,index)=>{
      const longest = Math.max(...keys.filter(key=>wideColumns.has(key)).map(key=>String(row[key] ?? '').length))
      const rowHeight = Math.max(18,Math.ceil(longest/62)*15+4)
      sheet.getRangeByIndexes(index+1,0,1,keys.length).format.rowHeight = rowHeight
    })
  }
}
book.recalculate()
const output = await SpreadsheetFile.exportXlsx(book)
const argument = process.argv.indexOf('--output')
const destination = argument < 0 ? path.join(root,'data','VastuVidya_Catalogue.xlsx') : process.argv[argument+1]
if (!destination?.toLowerCase().endsWith('.xlsx')) throw new Error('Provide an .xlsx path after --output.')
await output.save(path.resolve(destination))
if (process.argv.includes('--preview')) {
  const privateDir = path.join(root,'.local','workbook-previews')
  await fs.mkdir(privateDir,{recursive:true})
  for (const [name, range] of [['Catalogue_Index','A1:C26'],...entries.map(([name,rows])=>[title(name),`A1:${String.fromCharCode(64+Object.keys(rows[0]).length)}${Math.min(rows.length+1,8)}`])]) {
    const preview = await book.render({sheetName:name,range,scale:1,format:'png'})
    await fs.writeFile(path.join(privateDir,name+'.png'),new Uint8Array(await preview.arrayBuffer()))
  }
}

