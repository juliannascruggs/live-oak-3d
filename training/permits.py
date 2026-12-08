import csv,json,urllib.request,urllib.parse
Z=['78704','78703','78702','78745']
w="work_class='New' AND permit_class_mapped='Residential' AND permittype='BP' AND issue_date between '2018-01-01T00:00:00' and '2024-12-31T23:59:59' AND original_zip in(%s)"%",".join("'%s'"%z for z in Z)
rows=[];off=0
while True:
    q=urllib.parse.urlencode({'$where':w,'$limit':5000,'$offset':off,'$order':'permit_number'})
    d=json.load(urllib.request.urlopen("https://data.austintexas.gov/resource/3syk-w9eu.json?"+q,timeout=120))
    rows+=d;off+=5000
    if len(d)<5000:break
F=['permit_number','project_id','issue_date','original_address1','original_zip','permit_class','work_class','total_new_add_sqft','latitude','longitude','masterpermitnum']
w_=csv.DictWriter(open('candidates.csv','w',newline=''),F,extrasaction='ignore');w_.writeheader();w_.writerows(rows)
print(len(rows))
