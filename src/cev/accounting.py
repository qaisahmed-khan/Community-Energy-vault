def charge(use_wh, allowance=100000, tariff=20):
    return (max(0,use_wh-allowance)*tariff+500)//1000

def shares(weights, pool):
    weights=[max(0,int(w)) for w in weights]
    total=sum(weights)
    if not total or not pool:
        return [0]*len(weights)
    result=[pool*w//total for w in weights]
    order=sorted(range(len(weights)),key=lambda i:(-(pool*weights[i]%total),i))
    for i in order[:pool-sum(result)]:
        result[i]+=1
    return result

GOLDEN=[80000,90000,100000,110000,120000,100000,100000,100000,100000,100000]
