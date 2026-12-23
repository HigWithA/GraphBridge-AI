import test from 'node:test'
import assert from 'node:assert/strict'
import {lines,ask,esc} from '../dist/api.js'

test('NDJSON handles every UTF-8 split, blank lines and no final newline', async()=>{
  const input=new TextEncoder().encode('{"token":"ঢাকা 中文"}\r\n\n{"token":"[2]"}')
  for(let i=0;i<=input.length;i++){
    const src=new ReadableStream({start(c){c.enqueue(input.slice(0,i));c.enqueue(input.slice(i));c.close()}})
    const got=[]
    for await(const x of lines(src))got.push(x)
    assert.deepEqual(got,[{token:'ঢাকা 中文'},{token:'[2]'}])
  }
})
test('missing final result never becomes an answer', async t=>{
  t.mock.method(globalThis,'fetch',async()=>new Response('{"token":"draft"}\n'))
  await assert.rejects(ask('Q',{},false,new AbortController().signal,()=>{}),/Incomplete/)
})
test('a server event can report failure after HTTP 200',async t=>{
  t.mock.method(globalThis,'fetch',async()=>new Response('{"error":"model unavailable"}\n'))
  await assert.rejects(ask('Q',{},false,new AbortController().signal,()=>{}),/unavailable/)
})
test('user content is escaped before HTML insertion',()=>{
  assert.equal(esc('<img src="x">&'), '&lt;img src=&quot;x&quot;&gt;&amp;')
})
