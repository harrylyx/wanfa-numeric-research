// R11 no-casualty enumerator. It cannot score any battle after the first death.
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <vector>
using namespace std;
const int Max=141;
struct Stats { int n=0, ties=0, best=0, first=-1;
  void record(int id,int t){
    if(!t)return;
    n++;
    if(!best || best>t){ties=1;best=t;first=id;}
    else if(best==t)ties++;
  }
};
struct Unit {int tag,death[3]; double direct[3],extra[3];};
struct Event {int time,pos; bool even;};
struct Scene {double hp,pet;int count;};
Unit items[3][Max];
Scene env[3];
vector<Event> schedule;
Stats outcomes[343][7];
int groups[343];
int score(Unit* g[],int j) {
  const Scene& s=env[j];
  double hp[3]={s.hp,s.hp,s.hp};
  int front=0;
  int dead=min({g[0]->death[j],g[1]->death[j],g[2]->death[j]});
  for(auto e:schedule){
    if(e.time>dead)return 0;
    int i=e.pos;
    int last=front;
    hp[front]-=i==3?s.pet:g[i]->direct[j];
    if(e.even && i<3 && g[i]->extra[j] && front+1<s.count)
      for(int k=last+1;k<s.count;k++) if(hp[k]>=1e-9)hp[k]-=g[i]->extra[j];
    while(front<s.count && hp[front]<1e-9)front++;
    if(front==s.count)return e.time+3000;
  }
  return 0;
}
int main(){
  for(auto &s:env)cin>>s.count>>s.hp>>s.pet;
  for(auto &row:items)for(auto &u:row){
    cin>>u.tag;
    for(int j=0;j<3;j++)cin>>u.death[j]>>u.direct[j]>>u.extra[j];
  }
  assert(cin);
  const int period[]={1500,1800,2000,4000};
  for(int i=0;i<4;i++)
    for(int t=period[i];t<=70000;t+=period[i])schedule.push_back({t,i,(t/period[i])%2==0});
  stable_sort(schedule.begin(),schedule.end(),[](Event a,Event b){return a.time<b.time;});
  int q;
  cin>>q;
  bool sample=q!=0;
  for(int l=0;l<(sample?q:Max*Max*Max);l++) {
    int id=l;
    if(sample)cin>>id;
    assert(cin && id>=0 && id<Max*Max*Max);
    Unit* g[]={&items[0][id/Max/Max],&items[1][id/Max%Max],&items[2][id%Max]};
    int code=49*g[0]->tag+7*g[1]->tag+g[2]->tag;
    groups[code]++;
    int x[7]={score(g,0),score(g,1),score(g,2)};
    if(x[0] && x[1] && x[2]){
      x[3]=x[0]+x[1]+x[2];
      for(int j=0;j<3;j++)x[j+4]=x[3]+3*x[j];
    }
    for(int j=0;j<7;j++)outcomes[code][j].record(id,x[j]);
    if(sample){for(auto v:x)cout<<v<<" ";cout<<"\n";}
  }
  if(!sample)for(int i=0;i<343;i++)for(int j=0;j<7;j++){
    Stats a=outcomes[i][j];
    cout<<i<<" "<<j<<" "<<groups[i]<<" "<<a.n<<" "<<a.best<<" "<<a.ties<<" "<<a.first<<"\n";
  }
}
