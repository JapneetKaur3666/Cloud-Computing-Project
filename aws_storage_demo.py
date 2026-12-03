from pathlib import Path
import sys,subprocess,json,tempfile,hashlib,datetime
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from pipeline import read_orders
from job import mapped,reduced
cli=str(Path.home()/'AppData/Local/Programs/Amazon/AWSCLIV2/aws.exe')
def aws(*args):
    r=subprocess.run([cli,*args,'--profile','retail-lodger','--region','ap-southeast-2','--output','json','--no-cli-pager'],check=True,capture_output=True)
    return json.loads(r.stdout) if r.stdout.strip() else {}
stack=aws('cloudformation','describe-stacks','--stack-name','retail-ledger-storage')['Stacks'][0]
assert stack['StackStatus'] in ('CREATE_COMPLETE','UPDATE_COMPLETE')
out={i['OutputKey']:i['OutputValue'] for i in stack['Outputs']}
bucket,table=out['RawBucket'],out['ReportTable']
raw=(root/'orders.csv').read_bytes()
run=hashlib.sha256(raw).hexdigest()
key='raw/'+run+'.csv'
aws('s3api','put-object','--bucket',bucket,'--key',key,'--body',str(root/'orders.csv'))
with tempfile.TemporaryDirectory(dir=root) as tmp:
    path=Path(tmp)/'orders.csv'
    aws('s3api','get-object','--bucket',bucket,'--key',key,str(path))
    assert path.read_bytes()==raw
    report={k:{} for k in ('month','category','region','product','frequency')}
    count=0
    for kind,label,val in reduced(sorted(mapped(read_orders(path.read_bytes())))):
        if kind=='order':
            count+=1
            month=label[0]
            report['frequency'][month]=report['frequency'].get(month,0)+1
        else: report[kind][label]=val
    report.update(orders=count,revenue=sum(report['month'].values()),dataset='orders.csv',run=run,processed=datetime.datetime.now(datetime.timezone.utc).isoformat())
    assert (count,report['revenue'])==(6,350000)
    ops=[{'Put':{'TableName':table,'Item':{'id':{'S':i},'report':{'S':json.dumps(report)},'dataset':{'S':'orders.csv'},'processed':{'S':report['processed']}}}} for i in (run,'latest')]
    txn=Path(tmp)/'transaction.json'
    txn.write_text(json.dumps(ops))
    aws('dynamodb','transact-write-items','--transact-items','file://'+str(txn))
    k=Path(tmp)/'key.json'; k.write_text(json.dumps({'id':{'S':'latest'}}))
    item=aws('dynamodb','get-item','--consistent-read','--table-name',table,'--key','file://'+str(k))['Item']
    assert json.loads(item['report']['S'])==report
block=aws('s3api','get-public-access-block','--bucket',bucket)['PublicAccessBlockConfiguration']
assert all(block.values())
evidence=dict(region='ap-southeast-2',stack='retail-ledger-storage',status=stack['StackStatus'],bucket=bucket,table=table,public_access_block=block,object_key=key,report=report,computation='local Python mapper and reducer using input read back from S3')
(root/'aws-storage-verification.json').write_text(json.dumps(evidence,indent=2))
print(stack['StackStatus'],count,report['revenue'],'paise; S3 bytes and DynamoDB report verified')

