// A one-way projection of simulation decisions onto reviewed native row references.
// The input snapshot, logical source geometry and game physics are never modified.
const EVENT = 'hainan.cognition.event.v1'
const allowed = (values, value) => values.includes(value)
const exact = (obj, keys) => obj && typeof obj==='object' && !Array.isArray(obj)
  && Object.keys(obj).length===keys.length && keys.every(k => Object.hasOwn(obj, k))
const tick = n => Number.isSafeInteger(n) && n>=0

function validateValue(type, entity, data, entities) {
  switch (type) {
    case 'buildingUse':
      return entity.type==='building' && exact(data, ['use']) &&
        allowed(['housing','retail','office','education','health','civic','mixed','unknown'],data.use)
    case 'activity':
      return exact(data,['category']) && allowed(['work','rest','trade','travel','queue','shelter','unknown'],data.category)
    case 'demand':
      return exact(data,['persons']) && tick(data.persons)
    case 'roadState':
      return entity.type==='road' && exact(data,['status']) && allowed(['closed','delayed','clear'],data.status)
    case 'functionalLink':
      return exact(data,['target','relation']) && data.target!==entity.id && entities.has(data.target)
        && allowed(['served_by','supplies','visits','destination'],data.relation)
    default:
      return false
  }
}

export function createEventView(snapshot) {
  if(snapshot?.schema!=='haikou-world-v1' || snapshot.namespace!=='haikou' ||
      snapshot.coordinateReference!=='EPSG:32649' || !/^[a-f0-9]{64}$/.test(snapshot.bindingId) ||
      snapshot.nativeBinding?.revision!=='648759104e4518b8')
    throw Error('A reviewed Haikou 8815 snapshot is required')
  const {bindingId}=snapshot
  const entities=new Map(snapshot.entities.map(e=>[e.id, {
    id:e.id, type:e.type, rows:e.properties.nativeRows.map(({owner,table,row})=>({owner,table,row}))
  }]))
  const state=new Map()
  function receive(event) {
    if(!exact(event,['schema','bindingId','entityId','kind','revision','tick','until','value'])
      || event.schema!==EVENT || event.bindingId!==bindingId)
      throw Error('Wrong simulation event or native binding')
    const {entityId, kind, revision, tick:since, until, value}=event
    const entity=entities.get(entityId)
    if(!entity || typeof kind!=='string' || !validateValue(kind,entity,value,entities))
      throw Error('Unsupported entity or simulation value')
    if(!tick(since) || !tick(until) || until<=since || !Number.isSafeInteger(revision) || revision<1)
      throw Error('Invalid simulation clock or revision')
    const key=entityId+'/'+kind, prev=state.get(key)
    if(prev && revision===prev.revision && since===prev.tick && until===prev.until &&
      Object.keys(value).every(k=>prev.value[k]===value[k]))return false
    if(revision!==(prev?.revision??0)+1 || (prev && since<prev.tick))
      throw Error('Stale event or skipped revision')
    state.set(key,{entityId,kind,revision,tick:since,until,value:{...value}})
    return true
  }
  // Read the current overlay on a monotone simulation clock, not historical replay.
  function active(now,owner=null) {
    if(!tick(now))throw Error('Invalid simulation time')
    const result=[]
    for(const e of state.values()) {
      if(now<e.tick || now>=e.until)continue
      const rows=entities.get(e.entityId).rows.filter(r=>owner===null||r.owner===owner)
      if(owner!==null && !rows.length)continue
      result.push({...e,value:{...e.value},nativeRows:rows.map(r=>({...r})),basis:'simulation'})
    }
    return result
  }
  return {receive,active}
}
