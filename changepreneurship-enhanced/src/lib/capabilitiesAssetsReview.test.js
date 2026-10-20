import test from 'node:test'
import assert from 'node:assert/strict'
import { isCapabilitiesAssetsReview } from './capabilitiesAssetsReview.js'

const emptyReview={status:'not_provided',areas:{},venture_scope:null,accountable_role:null,review_on:null,
  asset_valuation_made:false,legal_ownership_determined:false,procurement_or_access_action_taken:false,quantitative_readiness_score_calculated:false}
const response={kind:'capabilities_assets',evaluated_on:'2026-09-23',next_item_id:null,malformed:false,launch_authorized:false,items:[{
  id:'draft',title:'',status:'needs_review',issues:[],field_errors:{},next_action:'Add a scoped plan.',
  evidence_status:'unlinked',linked_evidence:[],dependency_review:{status:'not_provided',items:[]},capabilities_assets_review:emptyReview,
}]}

test('review contract accepts a safe empty plan and its explicit non-execution boundary',()=>{
  assert.equal(isCapabilitiesAssetsReview(response),true)
  assert.equal(isCapabilitiesAssetsReview({...response,kind:'organisation_people'}),false)
  assert.equal(isCapabilitiesAssetsReview({...response,items:[{...response.items[0],evidence_status:'current',linked_evidence:[]}]}),false)
  assert.equal(isCapabilitiesAssetsReview({...response,items:[{...response.items[0],capabilities_assets_review:{...emptyReview,asset_valuation_made:true}}]}),false)
  assert.equal(isCapabilitiesAssetsReview({...response,items:[{...response.items[0],dependency_review:{status:'not_provided',items:[{}]}}]}),false)
})
