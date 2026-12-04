import assert from 'node:assert/strict'
import test from 'node:test'
import { fitMatrix, isVentureGraph, matrixContext, matrixEdgePath, matrixLayout } from './ventureMatrix.js'
const nodes = ['a', 'b', 'c', 'd'].map((id,index) => ({id,title:id,domain:index < 2 ? 'foundation' : 'market',outcome:'Purpose',state:null}))
const edges = [{id:'ab',source:'a',target:'b',origin:'canonical',type:'depends_on',status:'defined'}, {id:'ca',source:'c',target:'a',origin:'declared',type:'informed_by',status:'needs_review'}, {id:'cd',source:'c',target:'d',origin:'canonical',type:'depends_on',status:'defined'}]
const graph = { schema_version: 1, launch_authorized: false, nodes, edges }
test('context contains incoming and outgoing neighbours without unrelated second-hop work', () => {
  const view = matrixContext(graph,'a')
  assert.deepEqual(view.nodes.map(node=>node.id),['a','b','c'])
  assert.deepEqual(view.edges.map(edge=>edge.id),['ab','ca'])
  assert.deepEqual(matrixContext(graph,'a',{origin:'declared'}).edges.map(edge=>edge.id),['ca'])
  assert.deepEqual(matrixContext(graph,'a',{type:'conflicts_with'}).nodes.map(node=>node.id),['a'])
  assert.equal(matrixContext(graph,'a',{scope:'system'}).nodes.length,4)
})
test('context geometry separates reference basis from reverse impact and preserves edge direction', () => {
  const view=matrixContext(graph,'a'),layout=matrixLayout(view,'a','context')
  assert.ok(layout.positions.get('b').x < layout.positions.get('a').x)
  assert.ok(layout.positions.get('c').x > layout.positions.get('a').x)
  const path=matrixEdgePath(layout.positions.get('a'),layout.positions.get('b'))
  assert.match(path,/^M 353 /)
  assert.equal(matrixEdgePath(null,layout.positions.get('a')),null)
})
test('whole-system layout bounds every node and fit keeps its extent inside viewport', () => {
  const layout=matrixLayout(graph,'a','system')
  assert.equal(layout.positions.size,nodes.length)
  for(const rect of layout.positions.values()) {
    assert.ok(rect.x>=0 && rect.y>=0)
    assert.ok(rect.x+rect.width<=layout.width)
    assert.ok(rect.y+rect.height<=layout.height)
  }
  const fit=fitMatrix(layout,{width:800,height:650})
  assert.ok(fit.x>=0 && fit.y>=0)
  assert.ok(layout.width*fit.scale<=800 && layout.height*fit.scale<=650)
})
test('graph contract rejects invented types and duplicated identities but retains unavailable saved targets', () => {
  assert.ok(isVentureGraph(graph))
  assert.equal(isVentureGraph({...graph,schema_version:2}),false)
  assert.equal(isVentureGraph({...graph,nodes:[null]}),false)
  assert.equal(isVentureGraph({...graph,launch_authorized:true}),false)
  assert.equal(isVentureGraph({...graph,edges:[{...edges[0],status:'validated'}]}),false)
  assert.equal(isVentureGraph({...graph,nodes:[...nodes,nodes[0]]}),false)
  assert.equal(isVentureGraph({...graph,edges:[{...edges[0],origin:'inferred'}]}),false)
  assert.equal(isVentureGraph({...graph,edges:[{...edges[0],type:'auto_validated'}]}),false)
  const missing={id:'gone',source:'a',target:'unavailable',type:'depends_on',origin:'declared',status:'needs_review'}
  assert.ok(isVentureGraph({...graph,edges:[missing]}))
  assert.equal(matrixContext({...graph,edges:[missing]},'a').edges[0].target,'unavailable')
})
test('area navigation filters the system while context retains cross-area references', () => {
  const area = matrixContext(graph, 'a', { scope: 'system', domain: 'foundation' })
  assert.deepEqual(area.nodes.map(node => node.id), ['a', 'b'])
  assert.deepEqual(area.edges.map(edge => edge.id), ['ab'])
  const context = matrixContext(graph, 'a', { domain: 'foundation' })
  assert.deepEqual(context.nodes.map(node => node.id), ['a', 'b', 'c'])
  assert.deepEqual(context.edges.map(edge => edge.id), ['ab', 'ca'])
})

test('responsive complete-system packing fills wide, laptop and reserved-detail workspaces', async () => {
  const { workspaceMatrixLayout } = await import('./ventureMatrix.js')
  const counts = [4,3,6,2,4,5,5,5,2,4,4]
  const view = { nodes: counts.flatMap((count,domain) => Array.from({length:count},(_,index) => ({id:`${domain}_${index}`,domain:`area_${domain}`}))), edges: [] }
  for (const [width,height] of [[1536,740],[1176,740],[816,740],[780,565],[3000,1250]]) {
    const layout = workspaceMatrixLayout(view,{width,height}), fit = fitMatrix(layout,{width,height})
    assert.equal(layout.positions.size,44)
    assert.equal(layout.groups.length,11)
    assert.ok(layout.width*fit.scale >= width*.85, `${width}: uses width`)
    assert.ok(layout.height*fit.scale >= height*.85, `${width}: uses height`)
    for (const rect of layout.positions.values()) {
      assert.ok(rect.x*fit.scale+fit.x >= 0 && rect.y*fit.scale+fit.y >= 0)
      assert.ok((rect.x+rect.width)*fit.scale+fit.x <= width)
      assert.ok((rect.y+rect.height)*fit.scale+fit.y <= height)
    }
    for (let a=0;a<layout.groups.length;a++) for(let b=a+1;b<layout.groups.length;b++) {
      const x=layout.groups[a],y=layout.groups[b]
      assert.ok(x.x+x.width <= y.x || y.x+y.width <= x.x || x.y+x.height <= y.y || y.y+y.height <= x.y)
    }
  }
})
