import { Socket } from 'node:net'

const HERE = ['127.0.0.1', '::1', 'localhost']

type Connect = (this: Socket, ...given: unknown[]) => Socket
const connect = Reflect.get(Socket.prototype, 'connect') as Connect

/** Every connection of Node.js passes here, whoever opens it. */
Socket.prototype.connect = function (this: Socket, ...given: unknown[]) {
  const [first, second] = given.flat()
  const host = typeof first === 'object' ? (first as { host?: string }).host : second
  if (typeof host === 'string' && !HERE.includes(host))
    throw new Error(`Tests must not use the internet: ${host}`)
  return connect.apply(this, given)
}
