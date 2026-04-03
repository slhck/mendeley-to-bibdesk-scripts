-- Add Mendeley folder groups to the open BibDesk document
-- Run after opening library-bibdesk.bib in BibDesk

tell application "BibDesk"
    activate
    
    if (count of documents) is 0 then
        display dialog "No BibDesk document is open. Please open library-bibdesk.bib first." buttons {"OK"} default button "OK"
        return
    end if
    
    set theDoc to document 1
    set allPubs to publications of theDoc
    
    -- Group definitions (from Mendeley folders)
    set groupData to {¬
        {groupName:"HAS", citeKeys:{"Bouzakaria2014", "Chen2015", "Claeys2013", "Essaili2013", "Garcia2015", "Mok2011", "Seufert2013", "Seufert2014", "Tavakoli2014", "Yeganeh", "Yitong2013"}}, ¬
        {groupName:"HEVC", citeKeys:{"Hanhart2012", "Ohm2012a", "Pourazad2012"}}, ¬
        {groupName:"Mobile", citeKeys:{"Buchinger2009", "Buchinger2014", "Casas2013b", "DePessemier2012", "Hummelbrunner2009", "Hummelbrunner2010", "Ickin2012", "Jumisko-Pyykko2008a", "Ketyko2010a", "Knoche2009", "Moorthy2012", "Robitza2010", "Robitza2012"}}, ¬
        {groupName:"Subjective Tests", citeKeys:{"Buchinger2010b", "Corriveau1999", "DePessemier2012", "Hossfeld2013c", "Janowski2009", "Jumisko-Pyykko2008a", "Kortum2010", "Kulyk2013", "Moorthy2012", "Nezveda2010", "Pinson2014b", "Pitrey2012", "Zielinski2008"}}, ¬
        {groupName:"User Behavior", citeKeys:{"Johnson2005"}} ¬
    }
    
    repeat with gd in groupData
        set gName to groupName of gd
        set gKeys to citeKeys of gd
        
        -- Create the static group
        set newGroup to make new static group at theDoc with properties {name:gName}
        
        -- Add publications to the group by cite key
        repeat with ck in gKeys
            try
                set thePub to first publication of theDoc whose cite key is ck
                add thePub to newGroup
            end try
        end repeat
    end repeat
    
    save theDoc
    display dialog "Created 5 groups: HAS, HEVC, Mobile, Subjective Tests, User Behavior" buttons {"OK"} default button "OK"
end tell
