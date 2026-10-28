// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/// @notice Simulated euro accounting. No ETH or tokens represent the vault.
contract CommunityEnergyVault {
    enum YearStatus { UNINITIALIZED, OPEN, PREPARED, CLOSED }
    enum Kind { RULE, ADJUSTMENT }
    enum Status { NONE, VOTING, APPROVED, REJECTED, EXECUTED }
    struct Rule { uint32 version; uint64 allowanceWh; uint32 tariffCentsPerKWh; uint32 activatedPeriod; }
    struct Month { bool settled; uint32 period; uint32 ruleVersion; bytes32 originalBatchHash; uint32 revision; uint64[10] acceptedUseWh; int256[10] signedCreditWh; bytes32 correctionHash; }
    struct Invoice { bool exists; uint32 period; uint8 household; uint256 chargeCents; uint256 paidCents; }
    struct Year { YearStatus status; uint8 monthsSettled; int256[10] netCreditWh; uint256[10] snapshotWeights; uint256 snapshotAvailableCents; uint256 distributionPoolCents; uint256[10] allocations; bool[10] payoutConfirmed; }
    struct Proposal { uint64 id; Kind kind; Status status; address proposer; uint32 baseVersion; uint256 createdAt; uint256 deadline; uint8 yesCount; uint8 noCount; uint16 voterBitmap; bytes32 reasonHash; uint64 allowanceWh; uint32 tariffCentsPerKWh; uint32 effectivePeriod; uint32 period; uint8 household; uint64 newUseWh; uint64 oldUseWh; uint32 originalRuleVersion; bytes32 correctionHash; }
    address[10] public members;
    mapping(address => uint8) public memberIndexPlusOne;
    address public immutable oracle;
    address public immutable paymentRecorder;
    address public immutable keeper;
    uint16 public immutable startYear;
    uint16 public currentYear;
    uint32 public activeRuleVersion = 1;
    uint64 public activeProposalId;
    uint64 public nextProposalId = 1;
    uint256 public vaultCents;
    uint256 public reservedCents;
    uint256 public cumulativeReceiptsCents;
    uint256 public cumulativePayoutsCents;
    mapping(uint32 => Rule) private rules;
    mapping(uint32 => Month) private months;
    mapping(bytes32 => Invoice) private invoices;
    mapping(uint16 => Year) private yearData;
    mapping(uint64 => Proposal) private proposals;
    mapping(bytes32 => bool) private operations;
    mapping(bytes32 => bool) public receiptIds;
    mapping(bytes32 => bool) public payoutIds;

    error Unauthorized(); error InvalidInput(); error InvalidHousehold(); error InvalidPeriod();
    error DuplicateOperation(); error AlreadySettled(); error UnknownInvoice(); error Overpayment();
    error CorrectionPending(); error YearNotOpen(); error IncompleteYear(); error RuleActivationRequired();
    error ProposalBusy(); error InvalidProposal(); error AlreadyVoted(); error VotingClosed();
    error TooEarly(); error WrongVersion(); error AlreadyPaid(); error OutstandingPayouts();
    event CommunityCreated(address[10] members,address oracle,address paymentRecorder,address keeper,uint16 startYear,uint32 ruleVersion);
    event MonthSettled(uint32 indexed period,bytes32 batchHash,uint32 ruleVersion,bytes32 opId);
    event HouseholdSettled(uint32 indexed period,uint8 indexed household,uint64 useWh,int256 creditWh,bytes32 invoiceId,uint256 chargeCents);
    event PaymentRecorded(bytes32 indexed receiptId,bytes32 indexed invoiceId,uint8 household,uint32 invoicePeriod,uint16 collectionYear,uint256 amountCents,uint256 vaultCents);
    event AnnualPrepared(uint16 indexed year,uint256 availableCents,uint256 pool,uint256[10] weights,uint256[10] allocations,bytes32 opId);
    event PayoutRecorded(uint16 indexed year,uint8 indexed household,uint256 amountCents,bytes32 payoutId);
    event AnnualClosed(uint16 indexed year,bytes32 opId,uint16 nextYear);
    event ProposalCreated(uint64 indexed id,Kind kind,address proposer,uint32 baseVersion,uint256 deadline,bytes32 reasonHash,uint64 allowanceWh,uint32 tariff,uint32 effectivePeriod,uint32 period,uint8 household,uint64 newUseWh,bytes32 correctionHash);
    event VoteCast(uint64 indexed id,address indexed voter,bool support);
    event ProposalFinalized(uint64 indexed id,Status status,uint8 yesCount,uint8 noCount);
    event RuleActivated(uint64 indexed id,uint32 version,uint32 effectivePeriod);
    event AdjustmentApplied(uint64 indexed id,uint32 indexed period,uint8 household,uint64 oldUseWh,uint64 newUseWh,uint256 oldCharge,uint256 newCharge,int256 creditDelta,bytes32 correctionHash);

    constructor(address[10] memory m,address o,address p,address k,uint16 y) {
        if(y!=2027 || o==address(0)||p==address(0)||k==address(0)||o==p||o==k||p==k) revert InvalidInput();
        for(uint8 i;i<10;i++) { if(m[i]==address(0)||m[i]==o||m[i]==p||m[i]==k||memberIndexPlusOne[m[i]]!=0) revert InvalidInput(); memberIndexPlusOne[m[i]]=i+1; }
        members=m; oracle=o; paymentRecorder=p; keeper=k; startYear=y; currentYear=y;
        rules[1]=Rule(1,100000,20,0); yearData[y].status=YearStatus.OPEN;
        emit CommunityCreated(m,o,p,k,y,1);
    }
    modifier only(address a) { if(msg.sender!=a) revert Unauthorized(); _; }
    modifier member() { if(memberIndexPlusOne[msg.sender]==0) revert Unauthorized(); _; }
    function _open() internal view { if(yearData[currentYear].status!=YearStatus.OPEN) revert YearNotOpen(); }
    function nextPeriod() public view returns(uint32) { return 12*uint32(currentYear-startYear)+yearData[currentYear].monthsSettled; }
    function invoiceId(uint32 p,uint8 h) public view returns(bytes32) { return keccak256(abi.encode("CEV_INVOICE_V1",address(this),p,h)); }
    function _op(bytes32 id) internal { if(id==0) revert InvalidInput(); bytes32 key=keccak256(abi.encode(msg.sig,msg.sender,id)); if(operations[key]) revert DuplicateOperation(); operations[key]=true; }
    function _charge(uint64 useWh,Rule memory r) internal pure returns(uint256) { return useWh>r.allowanceWh ? (uint256(useWh-r.allowanceWh)*r.tariffCentsPerKWh+500)/1000 : 0; }
    function _liveAdjustment() internal view returns(bool) { return activeProposalId!=0 && proposals[activeProposalId].kind==Kind.ADJUSTMENT; }
    function settleMonth(uint32 p,uint32 version,uint64[10] calldata useWh,bytes32 hash,bytes32 opId) external only(oracle) {
        _open(); if(p!=nextPeriod()) revert InvalidPeriod(); if(yearData[currentYear].monthsSettled>=12) revert IncompleteYear();
        if(months[p].settled) revert AlreadySettled(); if(version!=activeRuleVersion) revert WrongVersion(); if(hash==0) revert InvalidInput();
        if(activeProposalId!=0) { Proposal storage q=proposals[activeProposalId]; if(q.kind==Kind.RULE && q.effectivePeriod<=p) revert RuleActivationRequired(); }
        _op(opId); Rule memory r=rules[activeRuleVersion]; Month storage m=months[p]; m.settled=true; m.period=p; m.ruleVersion=version; m.originalBatchHash=hash;
        for(uint8 i;i<10;i++) { if(useWh[i]>5000000) revert InvalidInput(); int256 d=int256(uint256(r.allowanceWh))-int256(uint256(useWh[i])); m.acceptedUseWh[i]=useWh[i]; m.signedCreditWh[i]=d; yearData[currentYear].netCreditWh[i]+=d; bytes32 id=invoiceId(p,i); uint256 c=_charge(useWh[i],r); invoices[id]=Invoice(true,p,i,c,0); emit HouseholdSettled(p,i,useWh[i],d,id,c); }
        yearData[currentYear].monthsSettled++; emit MonthSettled(p,hash,version,opId);
    }
    function recordPayment(bytes32 id,uint256 amount,bytes32 receiptId) external only(paymentRecorder) {
        _open(); Invoice storage v=invoices[id]; if(!v.exists) revert UnknownInvoice();
        if(_liveAdjustment()) { Proposal storage q=proposals[activeProposalId]; if(q.period==v.period&&q.household==v.household) revert CorrectionPending(); }
        if(amount==0) revert InvalidInput(); if(amount>v.chargeCents-v.paidCents) revert Overpayment(); if(receiptIds[receiptId]) revert DuplicateOperation(); _op(receiptId); receiptIds[receiptId]=true;
        v.paidCents+=amount; vaultCents+=amount; cumulativeReceiptsCents+=amount; emit PaymentRecorded(receiptId,id,v.household,v.period,currentYear,amount,vaultCents);
    }
    function prepareAnnualClose(uint16 y,bytes32 opId) external only(keeper) {
        _open(); if(y!=currentYear) revert InvalidPeriod(); Year storage a=yearData[y]; if(a.monthsSettled!=12) revert IncompleteYear(); if(_liveAdjustment()) revert CorrectionPending(); _op(opId);
        uint256 w; uint256 pool=vaultCents-reservedCents; uint256[10] memory remainders;
        for(uint8 i;i<10;i++) { if(a.netCreditWh[i]>0) a.snapshotWeights[i]=uint256(a.netCreditWh[i]); w+=a.snapshotWeights[i]; }
        a.snapshotAvailableCents=pool;
        if(w>0 && pool>0) {
            uint256 assigned; for(uint8 i;i<10;i++) { a.allocations[i]=pool*a.snapshotWeights[i]/w; remainders[i]=pool*a.snapshotWeights[i]%w; assigned+=a.allocations[i]; }
            bool[10] memory awarded;
            for(uint256 n;n<pool-assigned;n++) { uint8 best; bool found; for(uint8 i;i<10;i++) { if(!awarded[i] && a.snapshotWeights[i]>0 && (!found||remainders[i]>remainders[best])) { best=i; found=true; } } a.allocations[best]++; awarded[best]=true; }
            a.distributionPoolCents=pool; reservedCents+=pool;
        }
        a.status=YearStatus.PREPARED; emit AnnualPrepared(y,a.snapshotAvailableCents,a.distributionPoolCents,a.snapshotWeights,a.allocations,opId);
    }
    function recordPayout(uint16 y,uint8 h,bytes32 id) external only(paymentRecorder) {
        if(y!=currentYear||yearData[y].status!=YearStatus.PREPARED) revert InvalidPeriod(); if(h>=10) revert InvalidHousehold(); Year storage a=yearData[y];
        if(a.payoutConfirmed[h]) revert AlreadyPaid(); uint256 amount=a.allocations[h]; if(amount==0) revert InvalidInput(); if(reservedCents<amount||vaultCents<amount) revert OutstandingPayouts(); if(payoutIds[id]) revert DuplicateOperation(); _op(id); payoutIds[id]=true;
        a.payoutConfirmed[h]=true; vaultCents-=amount; reservedCents-=amount; cumulativePayoutsCents+=amount; emit PayoutRecorded(y,h,amount,id);
    }
    function finishAnnualClose(uint16 y,bytes32 id) external only(keeper) {
        if(y!=currentYear||yearData[y].status!=YearStatus.PREPARED) revert InvalidPeriod(); Year storage a=yearData[y];
        for(uint8 i;i<10;i++) if(a.allocations[i]>0&&!a.payoutConfirmed[i]) revert OutstandingPayouts(); if(reservedCents!=0) revert OutstandingPayouts(); _op(id);
        a.status=YearStatus.CLOSED; currentYear++; yearData[currentYear].status=YearStatus.OPEN; emit AnnualClosed(y,id,currentYear);
    }
    function _newProposal(Kind kind,bytes32 reason,bytes32 opId) internal returns(Proposal storage q) {
        if(activeProposalId!=0) revert ProposalBusy(); if(reason==0) revert InvalidInput(); _op(opId); uint64 id=nextProposalId++; activeProposalId=id; q=proposals[id]; q.id=id; q.kind=kind; q.status=Status.VOTING; q.proposer=msg.sender; q.baseVersion=activeRuleVersion; q.createdAt=block.timestamp; q.deadline=block.timestamp+120; q.reasonHash=reason;
    }
    function _emitProposal(Proposal storage q) internal { emit ProposalCreated(q.id,q.kind,q.proposer,q.baseVersion,q.deadline,q.reasonHash,q.allowanceWh,q.tariffCentsPerKWh,q.effectivePeriod,q.period,q.household,q.newUseWh,q.correctionHash); }
    function proposeRule(uint64 a,uint32 t,uint32 effective,bytes32 reason,bytes32 id) external member returns(uint64) {
        if(a>1000000||t>100||effective<nextPeriod()+1||effective>nextPeriod()+24) revert InvalidInput(); Proposal storage q=_newProposal(Kind.RULE,reason,id); q.allowanceWh=a; q.tariffCentsPerKWh=t; q.effectivePeriod=effective; _emitProposal(q); return q.id;
    }
    function proposeAdjustment(uint32 p,uint8 h,uint64 useWh,bytes32 hash,bytes32 reason,bytes32 id) external member returns(uint64) {
        _open(); if(h>=10) revert InvalidHousehold(); if(p/12!=currentYear-startYear||!months[p].settled) revert InvalidPeriod(); Invoice storage v=invoices[invoiceId(p,h)];
        if(v.paidCents>0) revert AlreadyPaid(); if(useWh>5000000||useWh==months[p].acceptedUseWh[h]||hash==0) revert InvalidInput();
        Proposal storage q=_newProposal(Kind.ADJUSTMENT,reason,id); q.period=p; q.household=h; q.newUseWh=useWh; q.oldUseWh=months[p].acceptedUseWh[h]; q.originalRuleVersion=months[p].ruleVersion; q.correctionHash=hash; _emitProposal(q); return q.id;
    }
    function _proposal(uint64 id,Status s) internal view returns(Proposal storage q) { q=proposals[id]; if(id==0||id!=activeProposalId||q.status!=s) revert InvalidProposal(); }
    function vote(uint64 id,bool support) external member { Proposal storage q=_proposal(id,Status.VOTING); if(block.timestamp>=q.deadline) revert VotingClosed(); uint16 bit=uint16(1)<<(memberIndexPlusOne[msg.sender]-1); if(q.voterBitmap&bit!=0) revert AlreadyVoted(); q.voterBitmap|=bit; if(support) q.yesCount++; else q.noCount++; emit VoteCast(id,msg.sender,support); }
    function finalizeProposal(uint64 id) external member { Proposal storage q=_proposal(id,Status.VOTING); if(block.timestamp<q.deadline) revert TooEarly(); q.status=q.yesCount>=8?Status.APPROVED:Status.REJECTED; if(q.status==Status.REJECTED) activeProposalId=0; emit ProposalFinalized(id,q.status,q.yesCount,q.noCount); }
    function activateRule(uint64 id) external member { _open(); Proposal storage q=_proposal(id,Status.APPROVED); if(q.kind!=Kind.RULE) revert InvalidProposal(); if(q.baseVersion!=activeRuleVersion) revert WrongVersion(); if(q.effectivePeriod!=nextPeriod()||yearData[currentYear].monthsSettled>=12) revert InvalidPeriod(); activeRuleVersion++; rules[activeRuleVersion]=Rule(activeRuleVersion,q.allowanceWh,q.tariffCentsPerKWh,q.effectivePeriod); q.status=Status.EXECUTED; activeProposalId=0; emit RuleActivated(id,activeRuleVersion,q.effectivePeriod); }
    function appendAdjustment(uint64 id) external only(oracle) {
        _open(); Proposal storage q=_proposal(id,Status.APPROVED); if(q.kind!=Kind.ADJUSTMENT||q.period/12!=currentYear-startYear) revert InvalidProposal(); Month storage m=months[q.period]; Invoice storage v=invoices[invoiceId(q.period,q.household)]; if(v.paidCents>0) revert AlreadyPaid(); if(m.acceptedUseWh[q.household]!=q.oldUseWh||m.ruleVersion!=q.originalRuleVersion) revert WrongVersion();
        int256 delta=int256(uint256(q.oldUseWh))-int256(uint256(q.newUseWh)); uint256 oldCharge=v.chargeCents; v.chargeCents=_charge(q.newUseWh,rules[m.ruleVersion]); m.acceptedUseWh[q.household]=q.newUseWh; m.signedCreditWh[q.household]+=delta; yearData[currentYear].netCreditWh[q.household]+=delta; m.revision++; m.correctionHash=q.correctionHash; q.status=Status.EXECUTED; activeProposalId=0;
        emit AdjustmentApplied(id,q.period,q.household,q.oldUseWh,q.newUseWh,oldCharge,v.chargeCents,delta,q.correctionHash);
    }
    function getCommunity() external view returns(address[10] memory,address,address,address,uint16,uint8,uint32,uint32,uint64) { return(members,oracle,paymentRecorder,keeper,currentYear,yearData[currentYear].monthsSettled,nextPeriod(),activeRuleVersion,activeProposalId); }
    function getRule(uint32 v) external view returns(Rule memory) { return rules[v]; }
    function getMonth(uint32 p) external view returns(Month memory) { return months[p]; }
    function getInvoice(bytes32 id) external view returns(Invoice memory) { return invoices[id]; }
    function getYear(uint16 y) external view returns(Year memory) { return yearData[y]; }
    function getVault() external view returns(uint256,uint256,uint256,uint256,uint256) { return(vaultCents,reservedCents,vaultCents-reservedCents,cumulativeReceiptsCents,cumulativePayoutsCents); }
    function getProposal(uint64 id) external view returns(Proposal memory) { return proposals[id]; }
    function hasVoted(uint64 id,address m) external view returns(bool) { uint8 n=memberIndexPlusOne[m]; return n>0&&(proposals[id].voterBitmap&(uint16(1)<<(n-1)))!=0; }
    function getOperationStatus(bytes4 selector,address caller,bytes32 id) external view returns(bool) { return operations[keccak256(abi.encode(selector,caller,id))]; }
}
