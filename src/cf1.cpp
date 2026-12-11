#include <iostream>
using namespace std;


int main () {


    int t,n,k;
    

    cin>>t;
    while(t--) {

         int count=0;

         cin>>n>>k;
        int b[n];
        char c;
        for(int i=0;i<n;i++) {
            cin>>c;
            b[i] = (c=='1')? 1:0;  
        }  // now we have nhoj fields , n and k

    int farms = n/k; 
   

    int p1=0,p2=k-1; // creating my window
    int found=0;
    while(p2<n) {

        while(p1<=p2) {
            if((b[p1]==1)) p1++;
            else {
                found=1;
                p1++;
                break;

            }
            
        }
        if(!found) count++;
        p2+=k;
        p1=p2-k+1;
        found=0; 

    }

   

     cout<< count<<endl;  // for every testcasew







    }






}