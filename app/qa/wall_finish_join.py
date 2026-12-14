"""Ray-check the exposed kitchen corner; a skinny end-grain stripe is not a wall face."""
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import APP, serve


def run():
    with sync_playwright() as p, serve(APP) as url:
        browser = p.webkit.launch()
        _, page, errors = open_editor(browser, url, touch=True)
        before, after = [page.evaluate('''async fix => {
          const T=await import('three');
          const {addRenderDetail}=await import('./render-detail.js');
          const copy=qaScene.getObjectByName('Ground floor').clone(true);
          if(fix)addRenderDetail(copy,[]);
          copy.updateMatrixWorld(true);
          // Probe at two heights above cabinets, centered on the plaster join.
          return [5,8].flatMap(y=>[-14.96,-14.93,-14.918,-14.913,-14.905,-14.90].map(z=>{
            const d=new T.Vector3(1,0,-.4).normalize();
            const start=new T.Vector3(29.146,y,z).addScaledVector(d,-.20);
            const hits=new T.Raycaster(start,d,0,.4).intersectObject(copy,true);
            const h=hits.find(h=>/Inside finish|Facade /.test(h.object.name));
            return [y,z,h?.object.name,h?.object.parent.name,h?.face.normal.clone().transformDirection(h.object.matrixWorld).toArray()];
          }));
        }''', fix) for fix in (False, True)]
        def exposed(row):
            _, _, name, parent, normal = row
            return name != 'Inside finish' or parent != 'Facade 8' or normal[0] >= -.999

        assert not errors, errors
        assert any(exposed(row) for row in before), 'Broken fixture must expose the end cap'
        assert not any(exposed(row) for row in after), 'End cap or substrate exposed in the plaster face'
        print(f'Kitchen joint: {sum(map(exposed, before))} → {sum(map(exposed, after))} exposed hits / {len(after)} rays')


if __name__ == '__main__':
    run()
