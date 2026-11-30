// Two replicas, one writer, no Byzantine faults. Educational state machine.
// CP rejects isolated reads; AP returns a visibly stale value. No real network fault.
export function initialPartitionState() {
  return {partitioned:false, primary:1, replica:1, policy:'CP', result:null, history:[]};
}
export function compareReads(state) {
  return {
    CP: state.partitioned ? {status:'UNAVAILABLE',value:null,stale:false}
      : {status:'AVAILABLE',value:state.replica,stale:state.replica!==state.primary},
    AP: {status:'AVAILABLE',value:state.replica,stale:state.replica!==state.primary},
  };
}
export function transition(state, action) {
  const next = {...state, history:[...state.history]};
  if (action === 'partition') { next.partitioned=true; next.result=null; }
  else if (action === 'heal') { next.partitioned=false; next.replica=next.primary; next.result=null; }
  else if (action === 'write') { next.primary++; if (!next.partitioned) next.replica=next.primary; next.result=null; }
  else if (action === 'CP' || action === 'AP') { next.policy=action; next.result=null; }
  else if (action === 'read') {
    next.result = compareReads(next)[next.policy];
  } else if (action === 'reset') return initialPartitionState();
  else throw new Error('Unknown partition action');
  next.history.push({action, primary:next.primary, replica:next.replica, result:next.result,...(action==='read'?{comparison:compareReads(next)}:{})});
  next.history=next.history.slice(-12);
  return next;
}
