#include <iostream>
#include <vector>
using namespace std;

int i=0;  // basically the curr Index working on
int count=0;

vector<int> s;

void bt ( vector<int> currTrack , int i )  {

    //base case :
    if(currTrack.size()==1) {
        count++;
        return;
    }  // if beautiful then cout answer/add to answer

    //take curr element:
    currTrack.push_back(s[i]);

//-------------------------------------------------
    int found=0;
    for(int j=0;j<s.size();j++) {
    if(s[j]^s[j+1]==0) { 
        currTrack.erase(currTrack.begin()+j+1);
        currTrack[j] = s[j]^1;
        found=1;
    }
    }
    if(found==0) return;  // no adjacent values shes not beautiful skip n move on
 
//---------------------------------------
    currTrack.pop_back();
     // remove latest element and start anew with currElement
    bt ({s[i]},i+1);
    bt (currTrack,i+1);
   
}

int main () {


    int t,n,k;

    
    

    cin>>t;
    while(t--) {

        
        cin>>n;
        vector<int> bs(n);
        s = bs;

        for(int k=0;k<n;k++) {
            cin>>s[k];
        }

        bt(s,0);
        cout<<count;


    }


}

