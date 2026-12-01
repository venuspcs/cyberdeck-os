import assert from 'node:assert/strict'; import { isConversational as c } from '../src/dsh.mjs'
for (const q of ['hello, what are you capable of doing?', 'hi', 'what is a python decorator?', 'how do I create a file in bash?', 'Tell me about yourself', 'explain how this project works']) assert.equal(c(q), true, q)
for (const q of ['Create a Python CLI that converts F to C', 'fix the bug in main.py', 'clone example.com into ./site', 'make a function that adds two numbers', 'Create a file hello.txt containing hi']) assert.equal(c(q), false, q)
console.log('route tests passed')
